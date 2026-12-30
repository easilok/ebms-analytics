import datetime as dt
import pandas as pd
import geopandas as gpd
import mgrs
from ebms_analytics.processing.utils import ensure_str, trim_str
from .ebms_api_types import (
    ATTRIBUTE_MAPPING,
    COMBINED_COLUMN_MAPPING,
    TERRITORY_COLUMN_MAPPING,
    EbmsAttributeMap,
)
from .ebms_api_data_cleaning import (
    PEOPLE_COLUMN_MAPPING,
    get_clean_name,
    get_clean_remark,
    get_clean_species,
)


def get_event_interval(event_date: dt.datetime | str, start_time: str | None, end_time: str | None):
    if start_time is None or len(start_time) == 0 or end_time is None or len(end_time) == 0:
        return (None, None)
    event_date_str = event_date
    if isinstance(event_date, dt.datetime):
        event_date_str = event_date.isoformat()
    start = dt.datetime.fromisoformat(f'{event_date_str} {start_time}')
    end = dt.datetime.fromisoformat(f'{event_date_str} {end_time}')
    if end < start:
        end += dt.timedelta(days=1)

    return (start, end)

def get_event_effort(start: dt.datetime | None, end: dt.datetime | None):
    if start is None or end is None:
        return None
    delta_seconds = (end - start).seconds
    hours = delta_seconds // 3600
    minutes = (delta_seconds % 3600) // 60

    return f"{hours} hours and {minutes} minutes of sampling time"


def attach_location_territory(
    occurrences: pd.DataFrame,
    geopackage_path='./resources/Continente_CAOP2025.gpkg',
    province_shape_path='./resources/Províncias_Corley2015.shp',
) -> pd.DataFrame:

    if occurrences.empty:
        return occurrences

    if len(geopackage_path) == 0:
        return occurrences

    occurrences_columns = list(occurrences.columns)
    # Portugal CAOP geopackage layer structure
    #                           name geometry_type
    # 0  cont_areas_administrativas       Polygon
    # 1              cont_distritos  MultiPolygon
    # 2             cont_freguesias  MultiPolygon
    # 3             cont_municipios  MultiPolygon
    # 4                  cont_nuts1  MultiPolygon
    # 5                  cont_nuts2  MultiPolygon
    # 6                  cont_nuts3  MultiPolygon
    # 7                 cont_trocos    LineString
    # 8                layer_styles          None
    # 9             inf_fonte_troco          None

    occurrences = gpd.GeoDataFrame(
        occurrences.copy(),
        geometry=gpd.points_from_xy(
            occurrences['decimal_longitude'],
            occurrences['decimal_latitude'],
        ),
        crs='EPSG:4326',
    )

    territory = gpd.read_file(
        geopackage_path,
        layer='cont_areas_administrativas',
    )

    if territory.crs is None:
        return occurrences

    occurrences = occurrences.to_crs(territory.crs)

    occurrences = gpd.sjoin(
        occurrences,
        territory,
        how='left',
        predicate='within',
    ).drop(columns='index_right', errors='ignore')

    provinces = gpd.read_file(province_shape_path)

    # Match coordinate systems
    provinces = provinces.to_crs(occurrences.crs)

    # Add province attributes to each occurrence
    occurrences = gpd.sjoin(
        occurrences,
        provinces,
        how='left',
        predicate='within',
    ).drop(columns='index_right', errors='ignore')

    occurrences = occurrences.rename(columns={val: key for key, val in TERRITORY_COLUMN_MAPPING.items()})

    columns_to_keep = occurrences_columns + list(TERRITORY_COLUMN_MAPPING.keys())
    occurrences = occurrences.reindex(columns=[c for c in columns_to_keep if c in occurrences.columns])
    occurrences['country'] = 'Portugal'

    return occurrences


def parse_ebms_occurrences(data: list[dict]):
    m = mgrs.MGRS()
    for occurrence in data:
        # Get attribute values
        for col, attr in ATTRIBUTE_MAPPING.items():
            occurrence[col] = get_ebms_attribute(occurrence, attr)
        # Move geo Point structure into coordinates
        occurrence['decimal_latitude'] = float(occurrence['geo'].split(',')[0])
        occurrence['decimal_longitude'] = float(occurrence['geo'].split(',')[1])
        occurrence['mgrs'] = m.toMGRS(occurrence['decimal_latitude'], occurrence['decimal_longitude'])
        # occurrence['individual_count'] = occurrence['individual_count'] or 0
        occurrence['individual_count'] = (occurrence.get('individual_count_inside') or 0) + (
            occurrence.get('individual_count_outside') or 0
        )
        occurrence['taxon_rank'] = ensure_str(occurrence['taxon_rank'], '-')
        occurrence['family'] = ensure_str(occurrence['family'], '-')
        occurrence['species_authorship'] = trim_str(
            ensure_str(occurrence['species_authorship']).replace('(', '').replace(')', '')
        )
        occurrence['scientific_name_authorship'] = trim_str(f'({occurrence["species_authorship"]})')
        occurrence['location'] = trim_str(occurrence['location'])
        # Trim contributor names and swap the ones found in the people map
        for column, is_clean_column in PEOPLE_COLUMN_MAPPING.items():
            occurrence[column], occurrence[is_clean_column] = get_clean_name(trim_str(occurrence[column]))
        # Clean species data from the species clean map, falling back to ingested eBMS values
        occurrence['ebms_species_name'] = trim_str(occurrence['ebms_species_name'])
        occurrence['species_name'] = occurrence['ebms_species_name']
        clean_species, occurrence['is_clean_species'] = get_clean_species(occurrence['ebms_species_name'])
        if clean_species is not None:
            occurrence.update(clean_species)
        elif isinstance(occurrence['species'], str):
            species = occurrence['species'].split(' ')
            if len(species) > 1:
                occurrence['epithet'] = species[1]
                occurrence['scientific_name'] = (
                    f'{trim_str(occurrence["species"])} {occurrence["scientific_name_authorship"]}'
                )
        occurrence['identification_remarks'], _ = get_clean_remark(occurrence['identification_remarks'])
        if isinstance(occurrence['image_filename'], list):
            occurrence['image_filename'] = [i['path'] for i in occurrence['image_filename']]
            occurrence['image_paths'] = [
                f'https://{occurrence["warehouse_url"]}/upload/{i}' for i in occurrence['image_filename']
            ]

        # Build event date components from that information
        event_date = dt.date.fromisoformat(occurrence['event_date'])
        occurrence['year'] = event_date.year
        occurrence['month'] = event_date.month
        occurrence['day'] = event_date.day
        occurrence['event_start'], occurrence['event_end'] = get_event_interval(
            occurrence['event_date'],
            occurrence['event_start_time'],
            occurrence['event_end_time'],
        )
        occurrence['sampling_effort'] = get_event_effort(occurrence['event_start'], occurrence['event_end'])

        # Remove combined data columns to ensure clean database insertion
        for col, _ in COMBINED_COLUMN_MAPPING.items():
            del occurrence[col]
    return data


def get_ebms_attribute(occurrence: dict, attribute: EbmsAttributeMap | None):
    """Converts an eBMS data attribute into a database column.

    Example:

    occurrences.attributes[].id == 133 -> "inside individual count"

    """
    if not isinstance(attribute, dict):
        return None

    attr_key = attribute.get('key')
    attr_id = attribute.get('id')
    default_value = attribute.get('default')
    parser_func = attribute.get('parser')

    if attr_key is None or attr_id is None:
        return None

    if attr_key not in occurrence or occurrence[attr_key] is None:
        return default_value

    for attr in occurrence[attr_key]:
        if 'id' in attr and str(attr['id']) == str(attr_id) and 'value' in attr:
            try:
                if callable(parser_func):
                    return parser_func(attr['value'])
                return attr['value']
            except:
                print(f'Could not parse {attr["value"]} using {str(parser_func)}')
                return default_value

    return default_value
