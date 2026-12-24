import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.Map;

public class LibraryManager {
    private static final int FINE_PER_DAY = 2;
    private final Map<String, LocalDate> issued = new HashMap<>();

    public void issueBook(String isbn) {
        issued.put(isbn, LocalDate.now().plusDays(14));
    }

    public long returnBook(String isbn) {
        LocalDate due = issued.remove(isbn);
        long late = ChronoUnit.DAYS.between(due, LocalDate.now());
        return late > 0 ? late * FINE_PER_DAY : 0;
    }
}
