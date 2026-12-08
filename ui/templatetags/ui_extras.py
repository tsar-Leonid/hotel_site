from django import template

register = template.Library()

@register.filter
def get_item(obj, name):
    """Достаёт значение поля объекта по имени (для форм изменения)."""
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, '')
