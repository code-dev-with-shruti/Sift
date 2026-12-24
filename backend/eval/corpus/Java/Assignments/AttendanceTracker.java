public class AttendanceTracker {
    private int held;
    private int attended;

    public void record(boolean present) {
        held++;
        if (present) attended++;
    }

    public double percentage() {
        return held == 0 ? 0 : 100.0 * attended / held;
    }

    /** How many lectures in a row must be attended to get back above 75 percent. */
    public int lecturesNeeded() {
        int extra = 0;
        while (100.0 * (attended + extra) / (held + extra) < 75) extra++;
        return extra;
    }
}
