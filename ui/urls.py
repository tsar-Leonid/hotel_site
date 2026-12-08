# Маршруты приложения. Все адреса и подписи — только на русском.
from django.urls import path
from . import views

urlpatterns = [
    path('вход/', views.login_view, name='login'),
    path('выход/', views.logout_view, name='logout'),
    path('', views.home, name='home'),

    # Справочники (только администратор): список, форма, удаление
    path('справочники/гостиницы/', views.dict_list, {'dict_name': 'hotels'}, name='hotels'),
    path('справочники/гостиницы/добавить/', views.dict_form, {'dict_name': 'hotels'}, name='hotels_add'),
    path('справочники/гостиницы/<int:pk>/', views.dict_form, {'dict_name': 'hotels'}, name='hotels_edit'),
    path('справочники/гостиницы/<int:pk>/удалить/', views.dict_delete, {'dict_name': 'hotels'}, name='hotels_delete'),

    path('справочники/категории/', views.dict_list, {'dict_name': 'categories'}, name='categories'),
    path('справочники/категории/добавить/', views.dict_form, {'dict_name': 'categories'}, name='categories_add'),
    path('справочники/категории/<int:pk>/', views.dict_form, {'dict_name': 'categories'}, name='categories_edit'),
    path('справочники/категории/<int:pk>/удалить/', views.dict_delete, {'dict_name': 'categories'}, name='categories_delete'),

    path('справочники/услуги/', views.dict_list, {'dict_name': 'services'}, name='services'),
    path('справочники/услуги/добавить/', views.dict_form, {'dict_name': 'services'}, name='services_add'),
    path('справочники/услуги/<int:pk>/', views.dict_form, {'dict_name': 'services'}, name='services_edit'),
    path('справочники/услуги/<int:pk>/удалить/', views.dict_delete, {'dict_name': 'services'}, name='services_delete'),

    path('справочники/клиенты/', views.dict_list, {'dict_name': 'clients'}, name='clients'),
    path('справочники/клиенты/добавить/', views.dict_form, {'dict_name': 'clients'}, name='clients_add'),
    path('справочники/клиенты/<int:pk>/', views.dict_form, {'dict_name': 'clients'}, name='clients_edit'),
    path('справочники/клиенты/<int:pk>/удалить/', views.dict_delete, {'dict_name': 'clients'}, name='clients_delete'),

    # Связь «один ко многим»: гостиница -> её номера
    path('номера/', views.rooms, name='rooms'),

    # Отчёты по хранимым функциям
    path('отчёты/', views.reports, name='reports'),

    # Ввод данных через представление v_stays_manage
    path('заселение/', views.stays, name='stays'),
    path('заселение/<int:booking_id>/изменить/', views.stay_edit, name='stay_edit'),
    path('заселение/<int:booking_id>/удалить/', views.stay_delete, name='stay_delete'),

    # Поиск
    path('поиск/', views.search, name='search'),
]
