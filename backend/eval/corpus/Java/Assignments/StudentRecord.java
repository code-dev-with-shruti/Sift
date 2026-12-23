public class StudentRecord {
    private final int rollNo;
    private final String name;
    private String branch;

    public StudentRecord(int rollNo, String name, String branch) {
        this.rollNo = rollNo;
        this.name = name;
        this.branch = branch;
    }

    public void transferBranch(String newBranch) {
        this.branch = newBranch;
    }

    @Override
    public String toString() {
        return rollNo + " " + name + " (" + branch + ")";
    }
}
