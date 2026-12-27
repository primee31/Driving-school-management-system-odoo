from app.core.database import Base
from app.models.crm_courses import Course, Enrollment, Enquiry
from app.models.finance_platform import (
    AuditLog,
    Expense,
    InstructorPayout,
    Invoice,
    Notification,
    PasswordResetToken,
    Payment,
    RevokedToken,
    SystemSetting,
)
from app.models.identity import Document, Instructor, Learner, Parent, Role, User
from app.models.licence_fleet import (
    FuelExpense,
    LicenceRecord,
    RTOTest,
    TrafficFine,
    Vehicle,
    VehicleMaintenance,
)
from app.models.scheduling import InstructorLeave, Lesson, LessonBooking, LessonProgress
from app.models.theory import MockTest, Question, TestResult

__all__ = [
    "Base",
    "Role",
    "User",
    "Instructor",
    "Learner",
    "Parent",
    "Document",
    "Enquiry",
    "Course",
    "Enrollment",
    "Lesson",
    "LessonBooking",
    "LessonProgress",
    "InstructorLeave",
    "Question",
    "MockTest",
    "TestResult",
    "Vehicle",
    "VehicleMaintenance",
    "FuelExpense",
    "TrafficFine",
    "LicenceRecord",
    "RTOTest",
    "Invoice",
    "Payment",
    "Expense",
    "InstructorPayout",
    "Notification",
    "RevokedToken",
    "PasswordResetToken",
    "AuditLog",
    "SystemSetting",
]
