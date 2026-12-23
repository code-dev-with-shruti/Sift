"""The labelled queries: what someone types, and the file or files that should come back.

Kinds:
  describe  remembers the content, not the words used in the file
  exact     remembers a name, number, command or identifier that is in the file
  folder    names a folder, so Sift must search only there
  detail    remembers something from deep inside a long document
  none      the file does not exist, so the right answer is "nothing found"

HOLDOUT queries are for reporting only. Don't look at them while tuning search, or the
score stops telling you how Sift does on queries it has not seen.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Query:
    id: str
    kind: str
    text: str
    expected: frozenset[str] = frozenset()

    @property
    def answerable(self) -> bool:
        return bool(self.expected)


def _q(id: str, kind: str, text: str, *expected: str) -> Query:
    return Query(id, kind, text, frozenset(expected))


QUERIES = [
    _q("d01", "describe", "the program that works out a student's average marks", "Java/Assignments/GradeCalculator.java"),
    _q("d02", "describe", "code that charges a fine when a book is brought back late", "Java/Assignments/LibraryManager.java"),
    _q("d03", "describe", "how many more classes do I have to attend to be allowed in the exam", "Java/Assignments/AttendanceTracker.java"),
    _q("d04", "describe", "java class that throws an error when you take out more money than you have", "Java/Assignments/BankAccount.java"),
    _q("d05", "describe", "flip the direction of a chain of nodes", "Java/Practice/ReverseLinkedList.java"),
    _q("d06", "describe", "cache that throws away the oldest unused item when it is full", "Java/Practice/LRUCache.java"),
    _q("d07", "describe", "two threads sharing a queue, one adds and the other removes", "Java/Practice/ProducerConsumer.java"),
    _q("d08", "describe", "notes on splitting tables to avoid repeated data", "College/Semester5/dbms-unit3-normalization.pdf"),
    _q("d09", "describe", "why short jobs get stuck behind a long one on the processor", "College/Semester5/os-scheduling-notes.docx"),
    _q("d10", "describe", "when are my sixth semester exams", "College/Semester6/exam-timetable-may.pdf"),
    _q("d11", "describe", "slides about public and private keys", "College/Semester6/infosec-cryptography.pptx"),
    _q("d12", "describe", "what papers do I need to apply for financial aid at college", "College/scholarship-form-checklist.txt"),
    _q("d13", "describe", "what time do they lock the hostel at night", "College/hostel-rules.docx"),
    _q("d14", "describe", "how much will I be paid during the summer internship", "Placement/offer-letter-nimbus.pdf"),
    _q("d15", "describe", "questions I was asked by the payments company", "Placement/interview-experience-orbit.md"),
    _q("d16", "describe", "presentation with the venue and dates of the college fest", "Events/techfest-plan.pptx"),
    _q("d17", "describe", "letter asking companies to fund our event", "Events/sponsorship-email-draft.txt"),
    _q("d18", "describe", "when do I have to start paying back the money I borrowed for studies", "Personal/Finance/education-loan-summary.docx"),
    _q("d19", "describe", "what to carry for climbing the hill at night", "Personal/Travel/trek-packing-list.md"),
    _q("d20", "describe", "tips for staying focused without distractions", "Notes/book-deep-work.md"),
    _q("d21", "describe", "app that works out who owes whom after a group holiday", "Projects/ExpenseSplitter/README.md"),
    _q("d22", "describe", "how much did each team member have to pay for the hardware", "Projects/SmartParking/bill-of-materials.txt"),
    _q("e01", "exact", "InsufficientFundsException", "Java/Assignments/BankAccount.java"),
    _q("e02", "exact", "removeEldestEntry", "Java/Practice/LRUCache.java"),
    _q("e03", "exact", "invoice INV-88213", "Personal/Finance/laptop-invoice.pdf"),
    _q("e04", "exact", "lsof port 8000", "Notes/linux-commands.txt"),
    _q("e05", "exact", "git reset --soft HEAD~1", "Notes/git-cheatsheet.md"),
    _q("e06", "exact", "BCNF super key", "College/Semester5/dbms-unit3-normalization.pdf"),
    _q("e07", "exact", "HC-SR04", "Projects/SmartParking/bill-of-materials.txt"),
    _q("e08", "exact", "Tessera Analytics", "Placement/campus-drive-schedule.pptx"),
    _q("e09", "exact", "192.168.10.0/26", "College/Semester5/cn-osi-model.pptx"),
    _q("e10", "exact", "LotFrontage missing values", "College/Semester6/ml-assignment-2.docx"),
    _q("f01", "folder", "resume in the Placement folder", "Placement/resume-2026.docx"),
    _q("f02", "folder", "find the README in the SmartParking folder", "Projects/SmartParking/README.md"),
    _q("f03", "folder", "exam timetable in the Semester5 folder", "College/Semester5/exam-timetable-nov.pdf"),
    _q("f04", "folder", "shortest path code in the Practice folder", "Java/Practice/GraphBfs.java"),
    _q("t01", "detail", "how accurate was the parking system compared with a person checking", "Projects/SmartParking/project-report.docx"),
    _q("t02", "detail", "the report where predicting how full the parking gets is a future idea", "Projects/SmartParking/project-report.docx"),
    _q("t03", "detail", "I released a change that sorted the queue by the wrong date column", "Placement/internship-report.docx"),
    _q("t04", "detail", "document where managers wanted large buttons instead of charts", "Placement/internship-report.docx"),
    _q("n01", "none", "my passport scan"),
    _q("n02", "none", "wedding guest list"),
    _q("n03", "none", "Python script for scraping cricket scores"),
    _q("n04", "none", "electricity bill for October"),
    _q("n05", "none", "notes on quantum computing"),
    _q("n06", "none", "rental agreement for the flat"),
    _q("n07", "none", "blood test report from the clinic"),
    _q("n08", "none", "Kubernetes deployment yaml"),
    _q("n09", "none", "guitar chords for a birthday song"),
    _q("n10", "none", "semester 7 exam timetable"),
]

HOLDOUT = frozenset({
    "d02", "d06", "d09", "d13", "d17", "d20", "e02", "e04", "e08", "f03", "t02", "t04",
    "n03", "n06", "n10",
})
