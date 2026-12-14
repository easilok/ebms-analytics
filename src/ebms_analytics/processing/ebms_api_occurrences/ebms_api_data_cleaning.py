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
