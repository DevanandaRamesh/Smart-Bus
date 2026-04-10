from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.serializers import BusScheduleSerializer, SearchRequestSerializer
from core.models import BusSchedule, Route


@api_view(["POST"])
@permission_classes([AllowAny])
def search_buses_ml(request):
    """
    Backward-compatible search endpoint.

    This endpoint used to create synthetic buses and schedules. It now returns
    only real schedules that already exist in the database.
    """

    serializer = SearchRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    source = serializer.validated_data["source"]
    destination = serializer.validated_data["destination"]
    travel_date = serializer.validated_data["travel_date"]
    passengers = serializer.validated_data["passengers"]

    routes = Route.objects.filter(
        source__icontains=source,
        destination__icontains=destination,
        is_active=True,
    )

    if not routes.exists():
        return Response(
            {
                "message": "No routes found for the given source and destination",
                "buses": [],
                "search_mode": "database_only",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    schedules = (
        BusSchedule.objects.filter(
            bus__route__in=routes,
            departure_time__date=travel_date,
            available_seats__gte=passengers,
            is_active=True,
        )
        .select_related("bus", "bus__agency", "bus__route")
        .order_by("departure_time")
    )

    if not schedules.exists():
        return Response(
            {
                "message": "No schedules available for the selected date.",
                "buses": [],
                "search_mode": "database_only",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    schedule_serializer = BusScheduleSerializer(schedules, many=True)
    return Response(
        {
            "message": f"Found {schedules.count()} buses",
            "search_mode": "database_only",
            "search_criteria": {
                "source": source,
                "destination": destination,
                "travel_date": travel_date,
                "passengers": passengers,
            },
            "buses": schedule_serializer.data,
        },
        status=status.HTTP_200_OK,
    )
