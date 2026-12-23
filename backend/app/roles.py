"""Authoritative role identifiers and role-specific navigation configuration."""

ROLE_TOURISM = 'Аналитик туристической организации'
ROLE_GOVERNMENT = 'Специалист органа власти'
ROLE_INVESTOR = 'Инвестор/девелопер'
ROLE_DOMAIN = 'Аналитик предметной области'

# Stable IDs distinguish tabs even when an owner has specified identical labels.
ROLE_TABS = {
    ROLE_TOURISM: [
        {'id': 'regional-overview', 'label': 'Обзор области', 'view': 'objects'},
        {'id': 'seasonality', 'label': 'Динамика и сезонность', 'view': 'placeholder'},
        {'id': 'reviews', 'label': 'Отзывы и восприятие', 'view': 'placeholder'},
        {'id': 'territory-compare', 'label': 'Сравнение территорий', 'view': 'placeholder'},
    ],
    ROLE_GOVERNMENT: [
        {'id': 'territory-monitor', 'label': 'Мониторинг территорий', 'view': 'placeholder'},
        {'id': 'infrastructure', 'label': 'Инфраструктура и проблемы', 'view': 'placeholder'},
        {'id': 'seasonality', 'label': 'Изменения и сезонность', 'view': 'placeholder'},
    ],
    ROLE_INVESTOR: [
        {'id': 'location-compare', 'label': 'Сравнение локаций', 'view': 'placeholder'},
        {'id': 'interest-seasonality', 'label': 'Интерес и сезонность', 'view': 'placeholder'},
        {'id': 'location-development', 'label': 'Характеристики и развитие', 'view': 'placeholder'},
    ],
    ROLE_DOMAIN: [
        {'id': 'coverage-1', 'label': 'Выборка и покрытие', 'view': 'placeholder'},
        {'id': 'coverage-2', 'label': 'Выборка и покрытие', 'view': 'placeholder'},
        {'id': 'territory-period', 'label': 'Сравнение территорий и периодов', 'view': 'placeholder'},
        {'id': 'export-data', 'label': 'Данные для выгрузки', 'view': 'placeholder'},
    ],
}
ROLES = tuple(ROLE_TABS.keys())
