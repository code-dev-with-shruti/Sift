import java.util.LinkedList;
import java.util.Queue;

public class ProducerConsumer {
    private final Queue<Integer> buffer = new LinkedList<>();
    private static final int LIMIT = 10;

    public synchronized void produce(int item) throws InterruptedException {
        while (buffer.size() == LIMIT) wait();
        buffer.add(item);
        notifyAll();
    }

    public synchronized int consume() throws InterruptedException {
        while (buffer.isEmpty()) wait();
        int item = buffer.poll();
        notifyAll();
        return item;
    }
}
