from rest_framework import serializers

from apps.properties.models import ALMATY_DISTRICTS, MAX_BUILDING_YEAR, Property


class PropertySerializer(serializers.ModelSerializer):
    district = serializers.ChoiceField(choices=[value for value, _ in ALMATY_DISTRICTS])
    building_year = serializers.IntegerField(
        min_value=1800, max_value=MAX_BUILDING_YEAR, required=False, allow_null=True
    )

    class Meta:
        model = Property
        fields = [
            "id", "property_type", "country", "city", "district", "address",
            "latitude", "longitude", "rooms", "total_area", "living_area", "kitchen_area",
            "floor", "total_floors", "building_year", "building_type", "condition",
        ]
        # City and country are fixed: DOMIO works in Almaty only.
        read_only_fields = ["id", "country", "city"]

    def validate(self, attrs):
        floor = attrs.get("floor", getattr(self.instance, "floor", None))
        total = attrs.get("total_floors", getattr(self.instance, "total_floors", None))
        if floor and total and floor > total:
            raise serializers.ValidationError({"floor": "Этаж не может быть выше этажности дома."})

        total_area = attrs.get("total_area", getattr(self.instance, "total_area", None))
        living = attrs.get("living_area")
        kitchen = attrs.get("kitchen_area")
        if total_area is not None:
            if living is not None and living > total_area:
                raise serializers.ValidationError({"living_area": "Жилая площадь не может быть больше общей."})
            if kitchen is not None and kitchen > total_area:
                raise serializers.ValidationError({"kitchen_area": "Площадь кухни не может быть больше общей."})
        return attrs
