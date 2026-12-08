import os
import pandas as pd
import requests
import sys
import time
from dotenv import load_dotenv
from sqlalchemy import desc, select
from ebms_analytics.db.utils import DbConfig, create_db_engine
from ebms_analytics.db.utils import insert_into_database
from ebms_analytics.db.models import EbmsOccurrence
from ebms_analytics.processing.utils import get_obj_path
from .ebms_api_types import COLUMN_MAPPING, COMBINED_COLUMN_MAPPING
from .ebms_api_utils import parse_ebms_occurrences, attach_location_territory


def _get_last_registered_occurrence(config, default: str) -> str:
    "Gets the most recent updated record"
    engine = create_db_engine(config)

    stmt = (
        select(
            EbmsOccurrence.updated_at,
        )
        .order_by(desc(EbmsOccurrence.updated_at))
        .limit(1)
    )

    with engine.begin() as conn:
        last_occurrence = conn.execute(stmt).first()
        if last_occurrence is None:
            return default

        return last_occurrence.updated_at.isoformat()


def _get_ebms_api_details():
    load_dotenv()

    warehouse_url = os.getenv('EBMS_WAREHOUSE_URL')
    user = os.getenv('EBMS_API_USER')
    password = os.getenv('EBMS_API_PASSWORD')
    project_id = os.getenv('EBMS_API_PROJECT_ID', 'REBNPORTUGAL')
    es_endpoint = os.getenv('EBMS_API_ES_ENDPOINT', 'es-occurrences')

    if not warehouse_url:
        raise ValueError('Missing warehouse api url as EBMS_WAREHOUSE_URL')
    if not user:
        raise ValueError('Missing warehouse api username as EBMS_API_USER')
    if not password:
        raise ValueError('Missing warehouse api password as EBMS_API_PASSWORD')

    return {
        'endpoint': f'{warehouse_url}/index.php/services/rest/{es_endpoint}/_search/?proj_id={project_id}',
        'username': user,
        'password': password,
    }


def _get_ebms_data(payload: dict):
    ebms_api_details = _get_ebms_api_details()
    username = ebms_api_details['username']
    password = ebms_api_details['password']

    headers = {
        'User-Agent': 'rebn-client',
        'Content-Type': 'application/json',
        'Authorization': f'USER:{username}:SECRET:{password}',
    }
    response = requests.get(ebms_api_details['endpoint'], json=payload, headers=headers)
    if response.status_code != 200:
        raise Exception(f'API request failed with status {response.status_code}')

    ebmsData = response.json()
    return ebmsData


def _get_ebms_data_from_api(data: list[dict]):
    occurrences = []
    for row in data:
        occurrence = {}
        for column, path in (COLUMN_MAPPING | COMBINED_COLUMN_MAPPING).items():
            occurrence[column] = get_obj_path(row['_source'], path)
        occurrence['ebms_id'] = row['_id']
        occurrences.append(occurrence)

    return occurrences


def get_ebms_data_page(last_updated_at: str, page: str | None = None):
    payload = {
        'size': 2000,
        'sort': {'metadata.updated_on': {'order': 'asc'}, 'id': {'order': 'asc'}},
        'query': {
            'bool': {
                'must': [
                    {
                        'range': {'event.date_start': {'gte': last_updated_at}},
                        #                 "query_string": {
                        #                     "query": 'location.name:"Belmiro"'
                        #                 }
                    }
                ]
            }
        },
    }

    if isinstance(page, list):
        payload['search_after'] = page
    ebms_data = _get_ebms_data(payload)
    if 'hits' not in ebms_data and 'hits' not in ebms_data['hits']:
        raise Exception('eBMS fetched occurrences has invalid structured')

    return ebms_data['hits']['hits'], ebms_data['hits']['total']['value']


def persist_ebms_occurrences(data: pd.DataFrame, db_config: DbConfig):
    insert_into_database(data, db_config, db_config['ebms_occurrence_table'])


def import_ebms_occurrences(db_config: DbConfig):
    last_updated_at = '1970-01-01'
    total = sys.maxsize
    inserted = 0
    page = None
    result = []

    last_updated_at = _get_last_registered_occurrence(db_config, '1970-01-01')

    print(f'Starting importing from {last_updated_at}')

    while inserted < total:
        ebms_data, total = get_ebms_data_page(last_updated_at, page)

        if total == 0:
            print('No new data to insert')
            break

        print(
            f'Fetched {inserted + len(ebms_data)} entries out of total {total} '
            f'({round((inserted + len(ebms_data)) / total * 100, 1)} %)'
        )

        if len(ebms_data) == 0:
            # No more results to fetch
            break

        # Parse fetched data
        occurrences = _get_ebms_data_from_api(ebms_data)
        parsed_occurrences = parse_ebms_occurrences(occurrences)
        # Extracts information for elastic cache pagination
        # https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results
        page = ebms_data[-1]['sort']
        inserted += len(parsed_occurrences)
        result.extend(parsed_occurrences)
        print(f'Adding {len(parsed_occurrences)} entries for a total {len(result)}')
        df = pd.DataFrame(parsed_occurrences)
        df = attach_location_territory(df)
        persist_ebms_occurrences(df, db_config)
        time.sleep(2)

    return result
