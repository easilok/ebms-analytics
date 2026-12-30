from typing import Callable, TypedDict


class EbmsAttributeMap(TypedDict):
    key: str
    id: int | str
    default: str | int | None
    parser: Callable | None


COLUMN_MAPPING = {
    'occurrence_id': 'id',
    'location_id': 'location.location_id',
    'location': 'location.name',
    'verbatim_locality': 'location.name',
    'event_date': 'event.date_start',
    'recorded_by': 'event.recorded_by',
    'identified_by': 'identification.identified_by',
    'validated_by': 'identification.verifier.name',
    'identification_verification_status': 'identification.verification_status',
    'release_status': 'metadata.release_status',
    'modified': 'metadata.updated_on',
    'survey': 'metadata.survey.title',
    'genus': 'taxon.genus',
    'species': 'taxon.species',
    'ebms_species_name': 'taxon.accepted_name',
    'species_name': 'taxon.accepted_name',
    'family': 'taxon.family',
    'subfamily': 'taxon.subfamily',
    'taxon_rank': 'taxon.taxon_rank',
    'taxon_meaning_id': 'taxon.taxon_meaning_id',
    'life_stage': 'occurrence.life_stage',
    'individual_count': 'occurrence.individual_count',
    'identification_remarks': 'occurrence.occurrence_remarks',
    'event_start': 'event.date_start',
    'event_end': 'event.date_end',
    'species_authorship': 'taxon.species_authorship',
    'year': 'event.year',
    'month': 'event.month',
    'event_id': 'event.event_id',
    'warehouse_url': 'warehouse',
    'image_filename': 'occurrence.media',
}


COMBINED_COLUMN_MAPPING = {
    'geo': 'location.point',
    'occurrence_attributes': 'occurrence.attributes',
    'event_attributes': 'event.attributes',
}

ATTRIBUTE_MAPPING: dict[str, EbmsAttributeMap] = {
    'individual_count_inside': {
        'key': 'occurrence_attributes',
        'id': 133,
        'default': 0,
        'parser': int,
    },
    'individual_count_outside': {
        'key': 'occurrence_attributes',
        'id': 898,
        'default': 0,
        'parser': int,
    },
    'event_start_time': {
        'key': 'event_attributes',
        'id': 1385,
        'default': None,
        'parser': str, # TODO: ensure a time format
    },
    'event_end_time': {
        'key': 'event_attributes',
        'id': 1386,
        'default': None,
        'parser': str, # TODO: ensure a time format
    },
}

# Columns: ['id', 'dtmnfr', 'freguesia', 'tipo_area_administrativa', 'municipio', 'distrito_ilha', 'nuts3_cod', 'nuts3', 'nuts2', 'nuts1', 'area_ha', 'perimetro_km', 'geometry']
# [{'id': 1, 'dtmnfr': '160938', 'freguesia': 'Vila de Punhe', 'tipo_area_administrativa': 'Área Principal', 'municipio': 'Viana do Castelo', 'distrito_ilha': 'Viana do Castelo', 'nuts3_cod': '111', 'nuts3': 'Alto Minho', 'nuts2': 'Norte', 'nuts1': 'Continente', 'area_ha': 602.67, 'perimetro_km': 12},
# {'id': 2, 'dtmnfr': '160935', 'freguesia': 'Vila Franca', 'tipo_area_administrativa': 'Área Principal', 'municipio': 'Viana do Castelo', 'distrito_ilha': 'Viana do Castelo', 'nuts3_cod': '111', 'nuts3': 'Alto Minho', 'nuts2': 'Norte', 'nuts1': 'Continente', 'area_ha': 714.6, 'perimetro_km': 11}]
TERRITORY_COLUMN_MAPPING = {
    'locality': 'freguesia',
    'municipality': 'municipio',
    'county': 'distrito_ilha',
    'state_province': 'Province',
    'region': 'nuts2',
}
