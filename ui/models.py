# Модели существующих таблиц базы «Гостиничная система».
# managed = False: таблицы созданы скриптами лабораторных,
# Django их только использует, но не создаёт и не меняет.
from django.db import models


class Hotel(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=20)
    stars = models.IntegerField()
    floors = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'hotels'


class RoomCategory(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=255)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        managed = False
        db_table = 'room_categories'


class Service(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        managed = False
        db_table = 'services'


class Client(models.Model):
    id = models.IntegerField(primary_key=True)
    last_name = models.CharField(max_length=255)
    first_name = models.CharField(max_length=255)
    middle_name = models.CharField(max_length=255, blank=True, null=True)
    birth_date = models.DateField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'clients'


class Room(models.Model):
    id = models.IntegerField(primary_key=True)
    room_number = models.CharField(max_length=10)
    floor = models.IntegerField()
    beds = models.IntegerField()
    category_id = models.IntegerField()
    hotel_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'rooms'


class StaysManage(models.Model):
    """Представление v_stays_manage (5 таблиц). Ввод данных идёт через него."""
    stay_id = models.IntegerField(primary_key=True)
    check_in = models.DateField()
    check_out = models.DateField(blank=True, null=True)
    payment_status = models.CharField(max_length=50)
    booking_id = models.IntegerField()
    client_id = models.IntegerField()
    category_id = models.IntegerField()
    guests = models.IntegerField()
    client_name = models.CharField(max_length=510)
    room_id = models.IntegerField()
    room_number = models.CharField(max_length=10)
    category_name = models.CharField(max_length=255)
    category_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        managed = False
        db_table = 'v_stays_manage'
