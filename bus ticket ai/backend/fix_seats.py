import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
django.setup()

from core.models import Bus, Seat

def generate_seats():
    buses = Bus.objects.all()
    for b in buses:
        current_count = Seat.objects.filter(bus=b).count()
        if current_count == 0:
            total = b.total_seats or 40
            print(f"Generating {total} seats for Bus {b.bus_number} ({b.id})")
            for i in range(1, total + 1):
                is_pink = i in [1, 2, 5, 6]
                Seat.objects.create(
                    bus=b,
                    seat_number=str(i),
                    row_number=(i-1)//4,
                    column_number=(i-1)%4,
                    is_pink_seat=is_pink,
                    seat_type='ladies_only' if is_pink else 'standard'
                )
        else:
            # Update existing seats to make sure 1, 2, 5, 6 are pink
            print(f"Updating seats 1, 2, 5, 6 for Bus {b.bus_number}")
            Seat.objects.filter(bus=b, seat_number__in=['1', '2', '5', '6']).update(
                is_pink_seat=True,
                seat_type='ladies_only'
            )

if __name__ == "__main__":
    generate_seats()
    print("Done!")
