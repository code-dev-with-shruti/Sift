import java.util.ArrayDeque;
import java.util.Deque;

public class ParkingLot {
    private final Deque<Integer> freeSlots = new ArrayDeque<>();

    public ParkingLot(int size) {
        for (int i = 1; i <= size; i++) freeSlots.add(i);
    }

    public int park() {
        if (freeSlots.isEmpty()) throw new IllegalStateException("Parking full");
        return freeSlots.poll();
    }

    public void leave(int slot) {
        freeSlots.addFirst(slot);
    }

    public static int charge(long minutes) {
        long hours = (minutes + 59) / 60;
        return (int) (20 + Math.max(0, hours - 1) * 10);
    }
}
