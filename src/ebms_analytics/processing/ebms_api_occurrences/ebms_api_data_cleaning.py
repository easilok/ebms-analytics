from functools import lru_cache
import pandas as pd
from ebms_analytics.processing.utils import trim_str

# Person columns cleaned through the people map, paired with their cleaning flag
PEOPLE_COLUMN_MAPPING = {
    'recorded_by': 'is_clean_recorded_by',
    'identified_by': 'is_clean_identified_by',
    'validated_by': 'is_clean_validated_by',
}


@lru_cache
def load_people_mapping(path: str = './resources/ebms_data_cleaning_people.csv') -> dict[str, str]:
    """Loads the raw -> clean person name map."""
    return pd.read_csv(path, dtype=str).set_index('Input')['Output'].to_dict()


def get_clean_name(value: str | None) -> tuple[str | None, bool]:
    """Maps a raw person name into its clean value, flagging whether it was mapped."""
    clean_value = load_people_mapping().get(value) if isinstance(value, str) else None
    if clean_value is None:
        return value, False

    return clean_value, True


@lru_cache
def load_remark_mapping(path: str = './resources/ebms_data_cleaning_remarks.csv') -> dict[str, str]:
    """Loads the raw -> clean person name map."""
    return pd.read_csv(path, dtype=str).set_index('Input')['Output'].to_dict()


def get_clean_remark(value: str | None) -> tuple[str | None, bool]:
    """Maps a raw person name into its clean value, flagging whether it was mapped."""
    clean_value = load_remark_mapping().get(value) if isinstance(value, str) else None
    if clean_value is None:
        return None, False

    return trim_str(clean_value), True


@lru_cache
def load_species_clean_map(
    path: str = './resources/SpeciesNames.csv',
    sep: str = ',',
    encoding: str = 'utf-8',
) -> dict[str, dict[str, str | None]]:
    """Loads the ingested eBMS name -> cleaned species fields map. First occurrence wins."""
    df = pd.read_csv(path, sep=sep, encoding=encoding, dtype=str)
    df = df.rename(columns={df.columns[0]: 'ebms_species_name'})
    df = df.drop_duplicates(subset='ebms_species_name', keep='first')

    clean_map = {}
    for row in df.itertuples(index=False):
        genus = row.genus if isinstance(row.genus, str) else None
        epithet = row.specificEpithet if isinstance(row.specificEpithet, str) else None
        authorship = row.scientificNameAuthorship if isinstance(row.scientificNameAuthorship, str) else ''
        authorship = trim_str(authorship.replace('(', '').replace(')', ''))
        if epithet:
            species_name = f'{genus} {epithet}'
        elif genus:
            species_name = genus
        else:
            species_name = row.ebms_species_name
        clean_map[row.ebms_species_name] = {
            'species_name': species_name,
            'family': row.family,
            'genus': genus,
            'epithet': epithet,
            'taxon_rank': row.taxonRank,
            'scientific_name': row.scientificName,
            'species_authorship': authorship,
            'scientific_name_authorship': f'({authorship})',
        }

    return clean_map


def get_clean_species(value: str | None) -> tuple[dict[str, str | None] | None, bool]:
    """Gets the cleaned species fields for an ingested eBMS name, flagging whether it was mapped."""
    clean_value = load_species_clean_map().get(value) if isinstance(value, str) else None
    if clean_value is None:
        return None, False

    return clean_value, True
