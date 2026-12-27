-- ==========================================================================
-- FirstGear Driving School — Complete Supabase PostgreSQL Schema (31 tables)
-- Generated directly from Alembic migrations (offline PostgreSQL DDL).
-- Run FIRST in Supabase SQL Editor on a fresh PostgreSQL database.
-- ==========================================================================

BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 28b5f4e4a44f

CREATE TABLE courses (
    id SERIAL NOT NULL, 
    code VARCHAR(30) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    vehicle_type VARCHAR(20) NOT NULL, 
    fee NUMERIC(10, 2) NOT NULL, 
    total_lessons INTEGER NOT NULL, 
    lesson_duration_minutes INTEGER NOT NULL, 
    includes_pickup BOOLEAN NOT NULL, 
    includes_theory BOOLEAN NOT NULL, 
    road_signs_class_included BOOLEAN NOT NULL, 
    simulator_sessions_included INTEGER NOT NULL, 
    includes_licence_assistance BOOLEAN NOT NULL, 
    licence_service_fee NUMERIC(10, 2) NOT NULL, 
    is_per_lesson BOOLEAN NOT NULL, 
    description TEXT, 
    is_active BOOLEAN NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code)
);

CREATE INDEX ix_courses_id ON courses (id);

CREATE TABLE mock_tests (
    id SERIAL NOT NULL, 
    title VARCHAR(120) NOT NULL, 
    description TEXT, 
    category VARCHAR(40) NOT NULL, 
    question_count INTEGER NOT NULL, 
    duration_minutes INTEGER NOT NULL, 
    pass_percentage INTEGER NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_mock_tests_id ON mock_tests (id);

CREATE TABLE questions (
    id SERIAL NOT NULL, 
    category VARCHAR(40) NOT NULL, 
    sign_code VARCHAR(40), 
    question_text TEXT NOT NULL, 
    option_a VARCHAR(255) NOT NULL, 
    option_b VARCHAR(255) NOT NULL, 
    option_c VARCHAR(255) NOT NULL, 
    option_d VARCHAR(255) NOT NULL, 
    correct_option VARCHAR(1) NOT NULL, 
    explanation TEXT, 
    is_active BOOLEAN NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_questions_category ON questions (category);

CREATE INDEX ix_questions_id ON questions (id);

CREATE TABLE roles (
    id SERIAL NOT NULL, 
    name VARCHAR(32) NOT NULL, 
    description VARCHAR(200), 
    PRIMARY KEY (id)
);

CREATE INDEX ix_roles_id ON roles (id);

CREATE UNIQUE INDEX ix_roles_name ON roles (name);

CREATE TABLE system_settings (
    key VARCHAR(80) NOT NULL, 
    value VARCHAR(255) NOT NULL, 
    label VARCHAR(160) NOT NULL, 
    description VARCHAR(300), 
    updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (key)
);

CREATE TABLE users (
    id SERIAL NOT NULL, 
    role_id INTEGER NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    email VARCHAR(160) NOT NULL, 
    phone VARCHAR(20), 
    password_hash VARCHAR(255) NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(role_id) REFERENCES roles (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_id ON users (id);

CREATE INDEX ix_users_phone ON users (phone);

CREATE INDEX ix_users_role_id ON users (role_id);

CREATE TABLE enquiries (
    id SERIAL NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    phone VARCHAR(20) NOT NULL, 
    email VARCHAR(160), 
    age INTEGER, 
    address TEXT, 
    pickup_address TEXT, 
    preferred_time_slot VARCHAR(60), 
    source VARCHAR(24) NOT NULL, 
    interested_course_id INTEGER, 
    vehicle_preference VARCHAR(20) NOT NULL, 
    has_existing_ll BOOLEAN NOT NULL, 
    prefer_woman_instructor BOOLEAN NOT NULL, 
    wants_trial BOOLEAN NOT NULL, 
    trial_lesson_date DATE, 
    trial_status VARCHAR(24), 
    status VARCHAR(24) NOT NULL, 
    notes TEXT, 
    follow_up_date DATE, 
    assigned_to_id INTEGER, 
    converted_learner_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assigned_to_id) REFERENCES users (id), 
    FOREIGN KEY(interested_course_id) REFERENCES courses (id)
);

CREATE INDEX ix_enquiries_full_name ON enquiries (full_name);

CREATE INDEX ix_enquiries_id ON enquiries (id);

CREATE INDEX ix_enquiries_phone ON enquiries (phone);

CREATE INDEX ix_enquiries_status ON enquiries (status);

CREATE TABLE instructors (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    employee_code VARCHAR(30) NOT NULL, 
    gender VARCHAR(16) NOT NULL, 
    shift_type VARCHAR(20) NOT NULL, 
    specialization VARCHAR(30) NOT NULL, 
    hourly_rate NUMERIC(10, 2) NOT NULL, 
    license_number VARCHAR(50), 
    experience_years INTEGER NOT NULL, 
    phone VARCHAR(20) NOT NULL, 
    is_available BOOLEAN NOT NULL, 
    joining_date DATE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id), 
    UNIQUE (employee_code), 
    UNIQUE (user_id)
);

CREATE INDEX ix_instructors_id ON instructors (id);

CREATE TABLE notifications (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    notif_type VARCHAR(40) NOT NULL, 
    title VARCHAR(160) NOT NULL, 
    message TEXT NOT NULL, 
    is_read BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_notifications_id ON notifications (id);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE instructor_leaves (
    id SERIAL NOT NULL, 
    instructor_id INTEGER NOT NULL, 
    leave_date DATE NOT NULL, 
    shift VARCHAR(20) NOT NULL, 
    reason VARCHAR(255), 
    status VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(instructor_id) REFERENCES instructors (id)
);

CREATE INDEX ix_instructor_leaves_id ON instructor_leaves (id);

CREATE INDEX ix_instructor_leaves_instructor_id ON instructor_leaves (instructor_id);

CREATE INDEX ix_instructor_leaves_leave_date ON instructor_leaves (leave_date);

CREATE TABLE instructor_payouts (
    id SERIAL NOT NULL, 
    instructor_id INTEGER NOT NULL, 
    period_start DATE NOT NULL, 
    period_end DATE NOT NULL, 
    lessons_count INTEGER NOT NULL, 
    hours_taught NUMERIC(8, 2) NOT NULL, 
    hourly_rate NUMERIC(10, 2) NOT NULL, 
    total_amount NUMERIC(10, 2) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    paid_date DATE, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(instructor_id) REFERENCES instructors (id)
);

CREATE INDEX ix_instructor_payouts_id ON instructor_payouts (id);

CREATE INDEX ix_instructor_payouts_instructor_id ON instructor_payouts (instructor_id);

CREATE TABLE learners (
    id SERIAL NOT NULL, 
    user_id INTEGER, 
    learner_code VARCHAR(30) NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    email VARCHAR(160), 
    phone VARCHAR(20) NOT NULL, 
    age INTEGER, 
    gender VARCHAR(16), 
    address TEXT, 
    pickup_address TEXT, 
    preferred_time_slot VARCHAR(60), 
    vehicle_preference VARCHAR(20) NOT NULL, 
    prefer_woman_instructor BOOLEAN NOT NULL, 
    has_existing_ll BOOLEAN NOT NULL, 
    existing_ll_number VARCHAR(60), 
    has_permanent_dl BOOLEAN NOT NULL, 
    emergency_contact VARCHAR(40), 
    converted_from_enquiry_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(converted_from_enquiry_id) REFERENCES enquiries (id), 
    FOREIGN KEY(user_id) REFERENCES users (id), 
    UNIQUE (user_id)
);

CREATE INDEX ix_learners_email ON learners (email);

CREATE INDEX ix_learners_full_name ON learners (full_name);

CREATE INDEX ix_learners_id ON learners (id);

CREATE UNIQUE INDEX ix_learners_learner_code ON learners (learner_code);

CREATE UNIQUE INDEX ix_learners_phone ON learners (phone);

CREATE TABLE vehicles (
    id SERIAL NOT NULL, 
    vehicle_code VARCHAR(20) NOT NULL, 
    registration_no VARCHAR(30) NOT NULL, 
    vehicle_type VARCHAR(20) NOT NULL, 
    make_model VARCHAR(80) NOT NULL, 
    year INTEGER NOT NULL, 
    dual_control BOOLEAN NOT NULL, 
    fuel_type VARCHAR(20) NOT NULL, 
    odometer_km INTEGER NOT NULL, 
    insurance_expiry DATE, 
    puc_expiry DATE, 
    fitness_expiry DATE, 
    last_service_date DATE, 
    next_service_due DATE, 
    status VARCHAR(24) NOT NULL, 
    breakdown_count INTEGER NOT NULL, 
    assigned_instructor_id INTEGER, 
    notes TEXT, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assigned_instructor_id) REFERENCES instructors (id), 
    UNIQUE (vehicle_code)
);

CREATE INDEX ix_vehicles_fitness_expiry ON vehicles (fitness_expiry);

CREATE INDEX ix_vehicles_id ON vehicles (id);

CREATE INDEX ix_vehicles_insurance_expiry ON vehicles (insurance_expiry);

CREATE INDEX ix_vehicles_puc_expiry ON vehicles (puc_expiry);

CREATE UNIQUE INDEX ix_vehicles_registration_no ON vehicles (registration_no);

CREATE INDEX ix_vehicles_status ON vehicles (status);

CREATE INDEX ix_vehicles_vehicle_type ON vehicles (vehicle_type);

CREATE TABLE documents (
    id SERIAL NOT NULL, 
    learner_id INTEGER NOT NULL, 
    doc_type VARCHAR(40) NOT NULL, 
    original_filename VARCHAR(255) NOT NULL, 
    stored_filename VARCHAR(255) NOT NULL, 
    mime_type VARCHAR(100), 
    verification_status VARCHAR(24) NOT NULL, 
    verified_by_id INTEGER, 
    notes TEXT, 
    uploaded_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(verified_by_id) REFERENCES users (id), 
    UNIQUE (stored_filename)
);

CREATE INDEX ix_documents_id ON documents (id);

CREATE INDEX ix_documents_learner_id ON documents (learner_id);

CREATE INDEX ix_documents_learner_type ON documents (learner_id, doc_type);

CREATE TABLE enrollments (
    id SERIAL NOT NULL, 
    enrollment_code VARCHAR(32) NOT NULL, 
    learner_id INTEGER NOT NULL, 
    course_id INTEGER NOT NULL, 
    preferred_vehicle_id INTEGER, 
    preferred_instructor_id INTEGER, 
    enrolled_date DATE NOT NULL, 
    total_lessons INTEGER NOT NULL, 
    extra_lessons_purchased INTEGER NOT NULL, 
    completed_lessons INTEGER NOT NULL, 
    late_cancelled_lessons INTEGER NOT NULL, 
    simulator_sessions_completed INTEGER NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    signature_data TEXT, 
    signed_at TIMESTAMP WITHOUT TIME ZONE, 
    review_requested BOOLEAN NOT NULL, 
    review_rating INTEGER, 
    review_comment TEXT, 
    next_course_offered_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(course_id) REFERENCES courses (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(next_course_offered_id) REFERENCES courses (id), 
    FOREIGN KEY(preferred_instructor_id) REFERENCES instructors (id), 
    FOREIGN KEY(preferred_vehicle_id) REFERENCES vehicles (id)
);

CREATE INDEX ix_enrollments_course_id ON enrollments (course_id);

CREATE UNIQUE INDEX ix_enrollments_enrollment_code ON enrollments (enrollment_code);

CREATE INDEX ix_enrollments_id ON enrollments (id);

CREATE INDEX ix_enrollments_learner_id ON enrollments (learner_id);

CREATE INDEX ix_enrollments_status ON enrollments (status);

CREATE TABLE fuel_expenses (
    id SERIAL NOT NULL, 
    vehicle_id INTEGER NOT NULL, 
    fill_date DATE NOT NULL, 
    liters NUMERIC(8, 2) NOT NULL, 
    cost NUMERIC(10, 2) NOT NULL, 
    odometer_km INTEGER, 
    station VARCHAR(120), 
    recorded_by_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(recorded_by_id) REFERENCES users (id), 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id)
);

CREATE INDEX ix_fuel_expenses_fill_date ON fuel_expenses (fill_date);

CREATE INDEX ix_fuel_expenses_id ON fuel_expenses (id);

CREATE INDEX ix_fuel_expenses_vehicle_id ON fuel_expenses (vehicle_id);

CREATE TABLE parents (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    relationship_type VARCHAR(30) NOT NULL, 
    consent_granted BOOLEAN NOT NULL, 
    consent_granted_at TIMESTAMP WITHOUT TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(user_id) REFERENCES users (id), 
    UNIQUE (user_id)
);

CREATE INDEX ix_parents_id ON parents (id);

CREATE INDEX ix_parents_learner_id ON parents (learner_id);

CREATE TABLE test_results (
    id SERIAL NOT NULL, 
    mock_test_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    total_questions INTEGER NOT NULL, 
    correct_answers INTEGER NOT NULL, 
    score_percentage INTEGER NOT NULL, 
    passed BOOLEAN NOT NULL, 
    time_taken_seconds INTEGER NOT NULL, 
    answers_json JSON, 
    taken_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(mock_test_id) REFERENCES mock_tests (id)
);

CREATE INDEX ix_test_results_id ON test_results (id);

CREATE INDEX ix_test_results_learner_id ON test_results (learner_id);

CREATE INDEX ix_test_results_mock_test_id ON test_results (mock_test_id);

CREATE TABLE vehicle_maintenance (
    id SERIAL NOT NULL, 
    vehicle_id INTEGER NOT NULL, 
    record_type VARCHAR(30) NOT NULL, 
    description TEXT NOT NULL, 
    service_date DATE NOT NULL, 
    cost NUMERIC(10, 2) NOT NULL, 
    odometer_km INTEGER, 
    vendor VARCHAR(120), 
    status VARCHAR(24) NOT NULL, 
    reported_by_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(reported_by_id) REFERENCES users (id), 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id)
);

CREATE INDEX ix_vehicle_maintenance_id ON vehicle_maintenance (id);

CREATE INDEX ix_vehicle_maintenance_service_date ON vehicle_maintenance (service_date);

CREATE INDEX ix_vehicle_maintenance_vehicle_id ON vehicle_maintenance (vehicle_id);

CREATE TABLE invoices (
    id SERIAL NOT NULL, 
    invoice_number VARCHAR(40) NOT NULL, 
    learner_id INTEGER NOT NULL, 
    enrollment_id INTEGER, 
    issue_date DATE NOT NULL, 
    due_date DATE, 
    course_fee NUMERIC(10, 2) NOT NULL, 
    extra_lesson_fee NUMERIC(10, 2) NOT NULL, 
    licence_service_fee NUMERIC(10, 2) NOT NULL, 
    discount_amount NUMERIC(10, 2) NOT NULL, 
    taxable_amount NUMERIC(10, 2) NOT NULL, 
    gst_applicable BOOLEAN NOT NULL, 
    gst_rate NUMERIC(5, 2) NOT NULL, 
    gst_amount NUMERIC(10, 2) NOT NULL, 
    govt_fee_amount NUMERIC(10, 2) NOT NULL, 
    total_amount NUMERIC(10, 2) NOT NULL, 
    paid_amount NUMERIC(10, 2) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    notes TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(enrollment_id) REFERENCES enrollments (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id)
);

CREATE INDEX ix_invoices_id ON invoices (id);

CREATE UNIQUE INDEX ix_invoices_invoice_number ON invoices (invoice_number);

CREATE INDEX ix_invoices_issue_date ON invoices (issue_date);

CREATE INDEX ix_invoices_learner_id ON invoices (learner_id);

CREATE INDEX ix_invoices_status ON invoices (status);

CREATE TABLE lessons (
    id SERIAL NOT NULL, 
    enrollment_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    instructor_id INTEGER NOT NULL, 
    vehicle_id INTEGER NOT NULL, 
    lesson_number INTEGER NOT NULL, 
    scheduled_date DATE NOT NULL, 
    start_time TIME WITHOUT TIME ZONE NOT NULL, 
    end_time TIME WITHOUT TIME ZONE NOT NULL, 
    duration_minutes INTEGER NOT NULL, 
    lesson_type VARCHAR(24) NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    is_extra BOOLEAN NOT NULL, 
    replaced_from_vehicle_id INTEGER, 
    replaced_from_instructor_id INTEGER, 
    notes TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(enrollment_id) REFERENCES enrollments (id), 
    FOREIGN KEY(instructor_id) REFERENCES instructors (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(replaced_from_instructor_id) REFERENCES instructors (id), 
    FOREIGN KEY(replaced_from_vehicle_id) REFERENCES vehicles (id), 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id)
);

CREATE INDEX ix_lessons_enrollment_id ON lessons (enrollment_id);

CREATE INDEX ix_lessons_id ON lessons (id);

CREATE INDEX ix_lessons_inst_date_time ON lessons (instructor_id, scheduled_date, start_time, end_time);

CREATE INDEX ix_lessons_instructor_id ON lessons (instructor_id);

CREATE INDEX ix_lessons_learner_id ON lessons (learner_id);

CREATE INDEX ix_lessons_scheduled_date ON lessons (scheduled_date);

CREATE INDEX ix_lessons_status ON lessons (status);

CREATE INDEX ix_lessons_veh_date_time ON lessons (vehicle_id, scheduled_date, start_time, end_time);

CREATE INDEX ix_lessons_vehicle_id ON lessons (vehicle_id);

CREATE TABLE licence_records (
    id SERIAL NOT NULL, 
    learner_id INTEGER NOT NULL, 
    enrollment_id INTEGER, 
    stage VARCHAR(32) NOT NULL, 
    doc_verification_status VARCHAR(24) NOT NULL, 
    ll_application_no VARCHAR(60), 
    ll_number VARCHAR(60), 
    ll_issue_date DATE, 
    ll_expiry_date DATE, 
    dl_number VARCHAR(60), 
    dl_obtained_date DATE, 
    rto_office VARCHAR(80) NOT NULL, 
    notes TEXT, 
    updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(enrollment_id) REFERENCES enrollments (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id)
);

CREATE INDEX ix_licence_records_id ON licence_records (id);

CREATE INDEX ix_licence_records_learner_id ON licence_records (learner_id);

CREATE INDEX ix_licence_records_ll_expiry_date ON licence_records (ll_expiry_date);

CREATE INDEX ix_licence_records_ll_issue_date ON licence_records (ll_issue_date);

CREATE INDEX ix_licence_records_stage ON licence_records (stage);

CREATE TABLE lesson_bookings (
    id SERIAL NOT NULL, 
    lesson_id INTEGER NOT NULL, 
    booked_by_user_id INTEGER, 
    pickup_required BOOLEAN NOT NULL, 
    pickup_address TEXT, 
    prefer_woman_instructor BOOLEAN NOT NULL, 
    booked_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    rescheduled_count INTEGER NOT NULL, 
    cancelled_at TIMESTAMP WITHOUT TIME ZONE, 
    cancel_reason VARCHAR(255), 
    late_cancel_deducted BOOLEAN NOT NULL, 
    reminder_sent_at TIMESTAMP WITHOUT TIME ZONE, 
    PRIMARY KEY (id), 
    FOREIGN KEY(booked_by_user_id) REFERENCES users (id), 
    FOREIGN KEY(lesson_id) REFERENCES lessons (id), 
    UNIQUE (lesson_id)
);

CREATE INDEX ix_lesson_bookings_id ON lesson_bookings (id);

CREATE TABLE lesson_progress (
    id SERIAL NOT NULL, 
    lesson_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    instructor_id INTEGER NOT NULL, 
    lesson_number INTEGER NOT NULL, 
    recorded_date DATE NOT NULL, 
    skills_practised VARCHAR(300), 
    steering_score INTEGER NOT NULL, 
    braking_score INTEGER NOT NULL, 
    parking_score INTEGER NOT NULL, 
    reversing_score INTEGER NOT NULL, 
    hill_start_score INTEGER NOT NULL, 
    road_awareness_score INTEGER NOT NULL, 
    overall_readiness INTEGER NOT NULL, 
    comments TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(instructor_id) REFERENCES instructors (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(lesson_id) REFERENCES lessons (id), 
    UNIQUE (lesson_id)
);

CREATE INDEX ix_lesson_progress_id ON lesson_progress (id);

CREATE INDEX ix_lesson_progress_instructor_id ON lesson_progress (instructor_id);

CREATE INDEX ix_lesson_progress_learner_id ON lesson_progress (learner_id);

CREATE TABLE payments (
    id SERIAL NOT NULL, 
    invoice_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    amount NUMERIC(10, 2) NOT NULL, 
    payment_method VARCHAR(20) NOT NULL, 
    payment_date DATE NOT NULL, 
    reference_no VARCHAR(80), 
    received_by_id INTEGER, 
    notes VARCHAR(255), 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(invoice_id) REFERENCES invoices (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(received_by_id) REFERENCES users (id)
);

CREATE INDEX ix_payments_id ON payments (id);

CREATE INDEX ix_payments_invoice_id ON payments (invoice_id);

CREATE INDEX ix_payments_learner_id ON payments (learner_id);

CREATE INDEX ix_payments_payment_date ON payments (payment_date);

CREATE TABLE rto_tests (
    id SERIAL NOT NULL, 
    licence_record_id INTEGER NOT NULL, 
    learner_id INTEGER NOT NULL, 
    attempt_number INTEGER NOT NULL, 
    test_date DATE NOT NULL, 
    test_slot VARCHAR(30), 
    assigned_vehicle_id INTEGER, 
    used_preferred_vehicle BOOLEAN NOT NULL, 
    result VARCHAR(20) NOT NULL, 
    extra_lessons_recommended INTEGER NOT NULL, 
    examiner_notes TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(assigned_vehicle_id) REFERENCES vehicles (id), 
    FOREIGN KEY(learner_id) REFERENCES learners (id), 
    FOREIGN KEY(licence_record_id) REFERENCES licence_records (id)
);

CREATE INDEX ix_rto_tests_id ON rto_tests (id);

CREATE INDEX ix_rto_tests_learner_id ON rto_tests (learner_id);

CREATE INDEX ix_rto_tests_licence_record_id ON rto_tests (licence_record_id);

CREATE INDEX ix_rto_tests_test_date ON rto_tests (test_date);

CREATE TABLE traffic_fines (
    id SERIAL NOT NULL, 
    vehicle_id INTEGER NOT NULL, 
    instructor_id INTEGER, 
    lesson_id INTEGER, 
    violation_date DATE NOT NULL, 
    violation_time TIMESTAMP WITHOUT TIME ZONE, 
    incident_clock VARCHAR(8), 
    violation_type VARCHAR(120) NOT NULL, 
    challan_number VARCHAR(60), 
    amount NUMERIC(10, 2) NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    notes TEXT, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(instructor_id) REFERENCES instructors (id), 
    FOREIGN KEY(lesson_id) REFERENCES lessons (id), 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id)
);

CREATE INDEX ix_traffic_fines_id ON traffic_fines (id);

CREATE INDEX ix_traffic_fines_instructor_id ON traffic_fines (instructor_id);

CREATE INDEX ix_traffic_fines_vehicle_id ON traffic_fines (vehicle_id);

CREATE INDEX ix_traffic_fines_violation_date ON traffic_fines (violation_date);

INSERT INTO alembic_version (version_num) VALUES ('28b5f4e4a44f') RETURNING alembic_version.version_num;

-- Running upgrade 28b5f4e4a44f -> 9c4a1d7f2b01

CREATE TABLE expenses (
    id SERIAL NOT NULL, 
    category VARCHAR(40) NOT NULL, 
    description VARCHAR(255) NOT NULL, 
    amount NUMERIC(10, 2) NOT NULL, 
    expense_date DATE NOT NULL, 
    vendor VARCHAR(120), 
    payment_method VARCHAR(20) DEFAULT 'upi' NOT NULL, 
    recorded_by_id INTEGER, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(recorded_by_id) REFERENCES users (id)
);

CREATE INDEX ix_expenses_id ON expenses (id);

CREATE INDEX ix_expenses_category ON expenses (category);

CREATE INDEX ix_expenses_expense_date ON expenses (expense_date);

UPDATE alembic_version SET version_num='9c4a1d7f2b01' WHERE alembic_version.version_num = '28b5f4e4a44f';

-- Running upgrade 9c4a1d7f2b01 -> d4f8b2a1c903

CREATE TABLE revoked_tokens (
    jti VARCHAR(64) NOT NULL, 
    user_id INTEGER, 
    expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    revoked_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (jti), 
    FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_revoked_tokens_user_id ON revoked_tokens (user_id);

CREATE INDEX ix_revoked_tokens_expires_at ON revoked_tokens (expires_at);

CREATE TABLE password_reset_tokens (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    token_hash VARCHAR(128) NOT NULL, 
    expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
    used_at TIMESTAMP WITHOUT TIME ZONE, 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id), 
    UNIQUE (token_hash)
);

CREATE INDEX ix_password_reset_tokens_id ON password_reset_tokens (id);

CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id);

CREATE UNIQUE INDEX ix_password_reset_tokens_token_hash ON password_reset_tokens (token_hash);

CREATE INDEX ix_password_reset_tokens_expires_at ON password_reset_tokens (expires_at);

CREATE TABLE audit_logs (
    id SERIAL NOT NULL, 
    user_id INTEGER, 
    user_email VARCHAR(160), 
    action VARCHAR(64) NOT NULL, 
    resource VARCHAR(120), 
    ip_address VARCHAR(64), 
    details VARCHAR(500), 
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_audit_logs_id ON audit_logs (id);

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

UPDATE alembic_version SET version_num='d4f8b2a1c903' WHERE alembic_version.version_num = '9c4a1d7f2b01';

-- Running upgrade d4f8b2a1c903 -> e7a1c4b9f205

ALTER TABLE users ADD COLUMN password_changed_at TIMESTAMP WITHOUT TIME ZONE;

UPDATE alembic_version SET version_num='e7a1c4b9f205' WHERE alembic_version.version_num = 'd4f8b2a1c903';

COMMIT;

