"""学业管理系统数据库 DDL（WKGDB v2 / PostgreSQL 风格受支持子集）。"""

from __future__ import annotations

SCHEMA_VERSION = 4

REQUIRED_TABLES = (
    "schema_meta",
    "person",
    "user_account",
    "sys_role",
    "sys_permission",
    "sys_account_role",
    "sys_role_permission",
    "registration_request",
    "role_request",
    "audit_log",
    "college",
    "major",
    "class_group",
    "student",
    "counselor",
    "teacher",
    "student_class_membership",
    "counselor_assignment",
    "course",
    "prerequisite",
    "semester",
    "classroom",
    "course_offering",
    "offering_teacher",
    "schedule",
    "enrollment",
    "enrollment_status_change",
    "grade",
    "grade_change",
    "course_evaluation",
    "system_config",
    "rule_threshold",
    "export_task",
    "cleanup_batch",
    "backup_record",
    "idempotency_record",
    "class_course_assignment",
    "classroom_reservation",
    "ai_service_config",
)

DDL_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS schema_meta (
        meta_key TEXT PRIMARY KEY,
        meta_value TEXT NOT NULL,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS person (
        person_id SERIAL PRIMARY KEY,
        full_name TEXT NOT NULL,
        gender TEXT,
        birth_date DATE,
        phone TEXT,
        email TEXT,
        id_number TEXT,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_account (
        account_id SERIAL PRIMARY KEY,
        person_id INT NOT NULL UNIQUE REFERENCES person(person_id),
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'disabled')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        last_login_at TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sys_role (
        role_id SERIAL PRIMARY KEY,
        role_code TEXT NOT NULL UNIQUE,
        role_name TEXT NOT NULL,
        description TEXT,
        builtin BOOLEAN NOT NULL DEFAULT false,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sys_permission (
        permission_id SERIAL PRIMARY KEY,
        permission_code TEXT NOT NULL UNIQUE,
        permission_name TEXT NOT NULL,
        module TEXT NOT NULL,
        description TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sys_account_role (
        account_role_id SERIAL PRIMARY KEY,
        account_id INT NOT NULL REFERENCES user_account(account_id),
        role_id INT NOT NULL REFERENCES sys_role(role_id),
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        assigned_by INT REFERENCES user_account(account_id),
        revoked_at TIMESTAMP,
        revoked_by INT REFERENCES user_account(account_id),
        UNIQUE (account_id, role_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sys_role_permission (
        role_permission_id SERIAL PRIMARY KEY,
        role_id INT NOT NULL REFERENCES sys_role(role_id),
        permission_id INT NOT NULL REFERENCES sys_permission(permission_id),
        granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (role_id, permission_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS registration_request (
        request_id SERIAL PRIMARY KEY,
        applicant_name TEXT NOT NULL,
        id_number TEXT,
        desired_username TEXT NOT NULL,
        contact TEXT,
        email TEXT,
        password_hash TEXT NOT NULL,
        reason TEXT,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'approved', 'rejected')),
        submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        reviewed_by INT REFERENCES user_account(account_id),
        reviewed_at TIMESTAMP,
        review_remark TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS role_request (
        request_id SERIAL PRIMARY KEY,
        account_id INT NOT NULL REFERENCES user_account(account_id),
        role_id INT NOT NULL REFERENCES sys_role(role_id),
        reason TEXT,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'approved', 'rejected')),
        submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        reviewed_by INT REFERENCES user_account(account_id),
        reviewed_at TIMESTAMP,
        review_remark TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_log (
        audit_id SERIAL PRIMARY KEY,
        actor_account_id INT REFERENCES user_account(account_id),
        actor_username TEXT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT,
        target_id TEXT,
        detail TEXT,
        result TEXT NOT NULL,
        ip_address TEXT,
        client_name TEXT,
        correlation_id TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS college (
        college_id SERIAL PRIMARY KEY,
        college_code TEXT NOT NULL UNIQUE,
        college_name TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS major (
        major_id SERIAL PRIMARY KEY,
        college_id INT NOT NULL REFERENCES college(college_id),
        major_code TEXT NOT NULL UNIQUE,
        major_name TEXT NOT NULL,
        degree TEXT,
        duration_years INT NOT NULL DEFAULT 4
            CHECK (duration_years BETWEEN 2 AND 8),
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS class_group (
        class_id SERIAL PRIMARY KEY,
        major_id INT NOT NULL REFERENCES major(major_id),
        class_code TEXT NOT NULL UNIQUE,
        class_name TEXT NOT NULL,
        grade_year INT NOT NULL,
        expected_graduation_year INT,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS counselor (
        counselor_id SERIAL PRIMARY KEY,
        person_id INT NOT NULL UNIQUE REFERENCES person(person_id),
        employee_no TEXT NOT NULL UNIQUE,
        title TEXT,
        hire_date DATE,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # 所属院系是 college 表的外键；legacy_department 仅保存 schema 2 遗留的
    # 自由文本院系，用于无损迁移和历史显示，新写入不再使用。
    """
    CREATE TABLE IF NOT EXISTS teacher (
        teacher_id SERIAL PRIMARY KEY,
        person_id INT NOT NULL UNIQUE REFERENCES person(person_id),
        employee_no TEXT NOT NULL UNIQUE,
        title TEXT,
        college_id INT REFERENCES college(college_id),
        legacy_department TEXT,
        hire_date DATE,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS student (
        student_id SERIAL PRIMARY KEY,
        person_id INT NOT NULL UNIQUE REFERENCES person(person_id),
        student_no TEXT NOT NULL UNIQUE,
        major_id INT NOT NULL REFERENCES major(major_id),
        current_class_id INT REFERENCES class_group(class_id),
        admission_year INT NOT NULL,
        study_status TEXT NOT NULL DEFAULT 'active'
            CHECK (study_status IN ('active', 'suspended', 'leave', 'graduated', 'withdrawn')),
        graduation_date DATE,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS student_class_membership (
        membership_id SERIAL PRIMARY KEY,
        student_id INT NOT NULL REFERENCES student(student_id),
        class_id INT NOT NULL REFERENCES class_group(class_id),
        start_date DATE NOT NULL,
        end_date DATE,
        is_current BOOLEAN NOT NULL DEFAULT true,
        change_reason TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (student_id, class_id, start_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS counselor_assignment (
        assignment_id SERIAL PRIMARY KEY,
        counselor_id INT NOT NULL REFERENCES counselor(counselor_id),
        class_id INT NOT NULL REFERENCES class_group(class_id),
        start_date DATE NOT NULL,
        end_date DATE,
        is_current BOOLEAN NOT NULL DEFAULT true,
        reason TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (counselor_id, class_id, start_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS course (
        course_id SERIAL PRIMARY KEY,
        course_code TEXT NOT NULL UNIQUE,
        course_name TEXT NOT NULL,
        college_id INT NOT NULL REFERENCES college(college_id),
        credits DECIMAL(4, 1) NOT NULL CHECK (credits > 0),
        total_hours INT NOT NULL CHECK (total_hours > 0),
        course_type TEXT,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS prerequisite (
        prerequisite_id SERIAL PRIMARY KEY,
        course_id INT NOT NULL REFERENCES course(course_id),
        prerequisite_course_id INT NOT NULL REFERENCES course(course_id),
        min_score DECIMAL(5, 2) NOT NULL DEFAULT 60
            CHECK (min_score >= 0 AND min_score <= 100),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (course_id, prerequisite_course_id),
        CHECK (course_id <> prerequisite_course_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS semester (
        semester_id SERIAL PRIMARY KEY,
        semester_code TEXT NOT NULL UNIQUE,
        academic_year TEXT NOT NULL,
        term INT NOT NULL CHECK (term IN (1, 2)),
        start_date DATE NOT NULL,
        end_date DATE NOT NULL,
        selection_start DATE,
        selection_end DATE,
        grade_entry_start DATE,
        grade_entry_end DATE,
        status TEXT NOT NULL DEFAULT 'planned'
            CHECK (status IN ('planned', 'active', 'closed', 'archived')),
        is_current BOOLEAN NOT NULL DEFAULT false,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK (end_date >= start_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom (
        classroom_id SERIAL PRIMARY KEY,
        building TEXT NOT NULL,
        room_number TEXT NOT NULL,
        capacity INT NOT NULL CHECK (capacity > 0),
        room_type TEXT,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'inactive')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (building, room_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS course_offering (
        offering_id SERIAL PRIMARY KEY,
        semester_id INT NOT NULL REFERENCES semester(semester_id),
        course_id INT NOT NULL REFERENCES course(course_id),
        section_no TEXT NOT NULL,
        capacity INT NOT NULL CHECK (capacity > 0),
        enrolled_count INT NOT NULL DEFAULT 0
            CHECK (enrolled_count >= 0 AND enrolled_count <= capacity),
        primary_teacher_id INT REFERENCES teacher(teacher_id),
        status TEXT NOT NULL DEFAULT 'draft'
            CHECK (status IN ('draft', 'open', 'closed', 'finished', 'cancelled')),
        usual_weight_percent INT NOT NULL DEFAULT 40
            CHECK (usual_weight_percent >= 0 AND usual_weight_percent <= 100),
        exam_weight_percent INT NOT NULL DEFAULT 60
            CHECK (exam_weight_percent >= 0 AND exam_weight_percent <= 100),
        min_students INT NOT NULL DEFAULT 0 CHECK (min_students >= 0),
        exam_type TEXT,
        course_code_snapshot TEXT NOT NULL,
        course_name_snapshot TEXT NOT NULL,
        credits_snapshot DECIMAL(4, 1) NOT NULL,
        course_type_snapshot TEXT,
        remark TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (semester_id, course_id, section_no),
        CHECK (usual_weight_percent + exam_weight_percent = 100)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS offering_teacher (
        offering_teacher_id SERIAL PRIMARY KEY,
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        teacher_id INT NOT NULL REFERENCES teacher(teacher_id),
        teaching_role TEXT NOT NULL DEFAULT 'lecturer'
            CHECK (teaching_role IN ('lecturer', 'assistant', 'coordinator')),
        workload_hours DECIMAL(5, 1) DEFAULT 0 CHECK (workload_hours >= 0),
        assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        assigned_by INT REFERENCES user_account(account_id),
        UNIQUE (offering_id, teacher_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS schedule (
        schedule_id SERIAL PRIMARY KEY,
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        classroom_id INT NOT NULL REFERENCES classroom(classroom_id),
        weekday INT NOT NULL CHECK (weekday BETWEEN 1 AND 7),
        start_period INT NOT NULL CHECK (start_period BETWEEN 1 AND 20),
        end_period INT NOT NULL CHECK (end_period BETWEEN 1 AND 20),
        start_week INT NOT NULL CHECK (start_week BETWEEN 1 AND 30),
        end_week INT NOT NULL CHECK (end_week BETWEEN 1 AND 30),
        schedule_type TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK (end_period >= start_period),
        CHECK (end_week >= start_week),
        UNIQUE (offering_id, weekday, start_period, start_week)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS enrollment (
        enrollment_id SERIAL PRIMARY KEY,
        student_id INT NOT NULL REFERENCES student(student_id),
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        status TEXT NOT NULL DEFAULT 'enrolled'
            CHECK (status IN ('enrolled', 'dropped', 'withdrawn', 'completed')),
        enrolled_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        dropped_at TIMESTAMP,
        drop_reason TEXT,
        status_updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (student_id, offering_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS enrollment_status_change (
        change_id SERIAL PRIMARY KEY,
        enrollment_id INT NOT NULL REFERENCES enrollment(enrollment_id),
        from_status TEXT,
        to_status TEXT NOT NULL,
        reason TEXT,
        changed_by INT REFERENCES user_account(account_id),
        changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS grade (
        grade_id SERIAL PRIMARY KEY,
        enrollment_id INT NOT NULL UNIQUE REFERENCES enrollment(enrollment_id),
        student_id INT NOT NULL REFERENCES student(student_id),
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        usual_score DECIMAL(5, 2) CHECK (usual_score >= 0 AND usual_score <= 100),
        exam_score DECIMAL(5, 2) CHECK (exam_score >= 0 AND exam_score <= 100),
        final_score DECIMAL(5, 2) CHECK (final_score >= 0 AND final_score <= 100),
        grade_point DECIMAL(3, 2),
        status TEXT NOT NULL DEFAULT 'draft'
            CHECK (status IN ('draft', 'submitted', 'locked', 'published')),
        entered_by INT REFERENCES user_account(account_id),
        entered_at TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        version INT NOT NULL DEFAULT 1,
        UNIQUE (student_id, offering_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS grade_change (
        change_id SERIAL PRIMARY KEY,
        grade_id INT NOT NULL REFERENCES grade(grade_id),
        old_score DECIMAL(5, 2),
        new_score DECIMAL(5, 2) NOT NULL CHECK (new_score >= 0 AND new_score <= 100),
        reason TEXT NOT NULL,
        request_status TEXT NOT NULL DEFAULT 'pending'
            CHECK (request_status IN ('pending', 'approved', 'rejected')),
        requested_by INT REFERENCES user_account(account_id),
        requested_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        reviewed_by INT REFERENCES user_account(account_id),
        reviewed_at TIMESTAMP,
        review_remark TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS course_evaluation (
        evaluation_id SERIAL PRIMARY KEY,
        student_id INT NOT NULL REFERENCES student(student_id),
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        enrollment_id INT NOT NULL REFERENCES enrollment(enrollment_id),
        teaching_score INT NOT NULL CHECK (teaching_score BETWEEN 1 AND 5),
        content_score INT NOT NULL CHECK (content_score BETWEEN 1 AND 5),
        workload_score INT NOT NULL CHECK (workload_score BETWEEN 1 AND 5),
        comment_text TEXT,
        anonymous BOOLEAN NOT NULL DEFAULT true,
        submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (student_id, offering_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS system_config (
        config_id SERIAL PRIMARY KEY,
        config_key TEXT NOT NULL UNIQUE,
        config_value TEXT,
        value_type TEXT NOT NULL DEFAULT 'string',
        description TEXT,
        updated_by INT REFERENCES user_account(account_id),
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ai_service_config (
        config_id INT PRIMARY KEY CHECK (config_id = 1),
        enabled BOOLEAN NOT NULL DEFAULT false,
        base_url TEXT NOT NULL,
        api_key TEXT,
        model TEXT NOT NULL,
        timeout_seconds DECIMAL(8, 2) NOT NULL CHECK (timeout_seconds > 0),
        max_output_tokens INT NOT NULL CHECK (max_output_tokens >= 0),
        temperature DECIMAL(4, 2) NOT NULL
            CHECK (temperature >= 0 AND temperature <= 2),
        updated_by INT REFERENCES user_account(account_id),
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rule_threshold (
        threshold_id SERIAL PRIMARY KEY,
        rule_key TEXT NOT NULL UNIQUE,
        numeric_value DECIMAL(12, 4) NOT NULL,
        description TEXT,
        updated_by INT REFERENCES user_account(account_id),
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS export_task (
        task_id SERIAL PRIMARY KEY,
        task_type TEXT NOT NULL,
        params_json TEXT,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
        file_path TEXT,
        requested_by INT REFERENCES user_account(account_id),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP,
        error_message TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cleanup_batch (
        batch_id SERIAL PRIMARY KEY,
        target_table TEXT NOT NULL,
        criteria_json TEXT,
        dry_run BOOLEAN NOT NULL DEFAULT true,
        scanned_count INT NOT NULL DEFAULT 0,
        deleted_count INT NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'completed'
            CHECK (status IN ('completed', 'failed')),
        reason TEXT,
        executed_by INT REFERENCES user_account(account_id),
        executed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backup_record (
        backup_id SERIAL PRIMARY KEY,
        backup_path TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'available'
            CHECK (status IN ('available', 'restored', 'failed')),
        checksum TEXT,
        file_count INT,
        total_bytes INT,
        note TEXT,
        created_by INT REFERENCES user_account(account_id),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        restored_at TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS idempotency_record (
        idempotency_id SERIAL PRIMARY KEY,
        idempotency_key TEXT NOT NULL UNIQUE,
        operation TEXT NOT NULL,
        request_hash TEXT NOT NULL,
        result_json TEXT NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS class_course_assignment (
        assignment_id SERIAL PRIMARY KEY,
        class_id INT NOT NULL REFERENCES class_group(class_id),
        offering_id INT NOT NULL REFERENCES course_offering(offering_id),
        assigned_by INT REFERENCES user_account(account_id),
        assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (class_id, offering_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS classroom_reservation (
        reservation_id SERIAL PRIMARY KEY,
        classroom_id INT NOT NULL REFERENCES classroom(classroom_id),
        semester_id INT NOT NULL REFERENCES semester(semester_id),
        reservation_date DATE NOT NULL,
        week_no INT NOT NULL CHECK (week_no BETWEEN 1 AND 30),
        weekday INT NOT NULL CHECK (weekday BETWEEN 1 AND 7),
        start_period INT NOT NULL CHECK (start_period BETWEEN 1 AND 20),
        end_period INT NOT NULL CHECK (end_period BETWEEN 1 AND 20),
        requested_seats INT NOT NULL CHECK (requested_seats > 0),
        whole_room BOOLEAN NOT NULL DEFAULT false,
        purpose TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
        requested_by INT NOT NULL REFERENCES user_account(account_id),
        requested_role TEXT NOT NULL
            CHECK (requested_role IN ('student', 'teacher', 'counselor')),
        reviewed_by INT REFERENCES user_account(account_id),
        reviewed_at TIMESTAMP,
        review_remark TEXT,
        cancel_reason TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK (end_period >= start_period)
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_student_major ON student(major_id)",
    "CREATE INDEX IF NOT EXISTS ix_student_class ON student(current_class_id)",
    "CREATE INDEX IF NOT EXISTS ix_membership_student ON student_class_membership(student_id)",
    "CREATE INDEX IF NOT EXISTS ix_membership_class ON student_class_membership(class_id)",
    "CREATE INDEX IF NOT EXISTS ix_counselor_assignment_class ON counselor_assignment(class_id)",
    "CREATE INDEX IF NOT EXISTS ix_course_college ON course(college_id)",
    "CREATE INDEX IF NOT EXISTS ix_offering_semester ON course_offering(semester_id)",
    "CREATE INDEX IF NOT EXISTS ix_offering_course ON course_offering(course_id)",
    "CREATE INDEX IF NOT EXISTS ix_offering_teacher_offering ON offering_teacher(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_offering_teacher_teacher ON offering_teacher(teacher_id)",
    "CREATE INDEX IF NOT EXISTS ix_schedule_offering ON schedule(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_schedule_classroom ON schedule(classroom_id)",
    "CREATE INDEX IF NOT EXISTS ix_enrollment_student ON enrollment(student_id)",
    "CREATE INDEX IF NOT EXISTS ix_enrollment_offering ON enrollment(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_enrollment_status_change ON enrollment_status_change(enrollment_id)",
    "CREATE INDEX IF NOT EXISTS ix_grade_offering ON grade(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_grade_student ON grade(student_id)",
    "CREATE INDEX IF NOT EXISTS ix_grade_change_grade ON grade_change(grade_id)",
    "CREATE INDEX IF NOT EXISTS ix_evaluation_offering ON course_evaluation(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_audit_actor ON audit_log(actor_account_id)",
    "CREATE INDEX IF NOT EXISTS ix_audit_created ON audit_log(created_at)",
    "CREATE INDEX IF NOT EXISTS ix_registration_status ON registration_request(status)",
    "CREATE INDEX IF NOT EXISTS ix_role_request_status ON role_request(status)",
    "CREATE INDEX IF NOT EXISTS ix_class_course_assignment_class ON class_course_assignment(class_id)",
    "CREATE INDEX IF NOT EXISTS ix_class_course_assignment_offering ON class_course_assignment(offering_id)",
    "CREATE INDEX IF NOT EXISTS ix_classroom_reservation_classroom ON classroom_reservation(classroom_id)",
    "CREATE INDEX IF NOT EXISTS ix_classroom_reservation_date ON classroom_reservation(reservation_date)",
    "CREATE INDEX IF NOT EXISTS ix_classroom_reservation_semester ON classroom_reservation(semester_id)",
    "CREATE INDEX IF NOT EXISTS ix_classroom_reservation_requester ON classroom_reservation(requested_by)",
    "CREATE INDEX IF NOT EXISTS ix_classroom_reservation_status ON classroom_reservation(status)",
)

# 这些索引依赖旧库迁移补上的列，必须在迁移后执行（新库同样在迁移后创建）。
POST_MIGRATION_DDL_STATEMENTS = (
    "CREATE INDEX IF NOT EXISTS ix_teacher_college ON teacher(college_id)",
)
