import java.util.Scanner;

public class GradeCalculator {
    static double average(int[] marks) {
        int total = 0;
        for (int m : marks) total += m;
        return (double) total / marks.length;
    }

    static char grade(double avg) {
        if (avg >= 90) return 'A';
        if (avg >= 75) return 'B';
        if (avg >= 60) return 'C';
        return 'F';
    }

    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int[] marks = new int[5];
        for (int i = 0; i < 5; i++) marks[i] = sc.nextInt();
        double avg = average(marks);
        System.out.println("Average: " + avg + " Grade: " + grade(avg));
    }
}
