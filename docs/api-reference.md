# Python Facade / HTTP API 参考

本文件由当前代码的公开 Facade 方法签名生成，接口以本文件与各门面代码一致为准。

每个方法对应 HTTP 路由 `POST /api/{facade}/{method}`。完整 HTTP 传输约定、请求体形状、认证和错误码见 [http-api.md](http-api.md)。
CSV 数据集与列定义见 [csv-import-export.md](csv-import-export.md)。

说明：

- 表中的 `token` 参数由 HTTP 层从 `Authorization: Bearer <session_token>` 请求头注入，不需要放进请求体。
- `Python 调用` 中的参数是网关实际接受的原生参数；单个 DTO 参数的接口在 HTTP 请求体中可直接传该 DTO 字段，也可用 `{"request": {...}}`。
- 参数类型是 Python 类型注解在接口层的公开名称；`未列出的字段` 由对应 DTO 的默认值决定。
- `auth.login`、`auth.submit_registration` 不需要 token；其余方法都需要 token。

## auth

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/auth/change_password` | `auth.change_password(token, request: ChangePasswordRequest)` | `request: ChangePasswordRequest` |
| `POST /api/auth/current_user` | `auth.current_user(token)` | 无 |
| `POST /api/auth/get_permissions` | `auth.get_permissions(token)` | 无 |
| `POST /api/auth/login` | `auth.login(request: LoginRequest)` | `request: LoginRequest` |
| `POST /api/auth/logout` | `auth.logout(token)` | 无 |
| `POST /api/auth/submit_registration` | `auth.submit_registration(request: RegistrationSubmitRequest)` | `request: RegistrationSubmitRequest` |
| `POST /api/auth/submit_role_request` | `auth.submit_role_request(token, request: RoleRequestSubmitRequest)` | `request: RoleRequestSubmitRequest` |

## student

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/student/affiliation` | `student.affiliation(token)` | 无 |
| `POST /api/student/ai_summary` | `student.ai_summary(token, request: StudentAiSummaryRequest)` | `request: StudentAiSummaryRequest` |
| `POST /api/student/apply_classroom_reservation` | `student.apply_classroom_reservation(token, request: ClassroomReservationApplyRequest)` | `request: ClassroomReservationApplyRequest` |
| `POST /api/student/available_classrooms` | `student.available_classrooms(token, request: ClassroomAvailabilityRequest)` | `request: ClassroomAvailabilityRequest` |
| `POST /api/student/available_courses` | `student.available_courses(token, request: StudentCourseQueryRequest)` | `request: StudentCourseQueryRequest` |
| `POST /api/student/cancel_classroom_reservation` | `student.cancel_classroom_reservation(token, request: ClassroomReservationCancelRequest)` | `request: ClassroomReservationCancelRequest` |
| `POST /api/student/drop` | `student.drop(token, request: DropRequest)` | `request: DropRequest` |
| `POST /api/student/enroll` | `student.enroll(token, request: EnrollRequest)` | `request: EnrollRequest` |
| `POST /api/student/evaluate` | `student.evaluate(token, request: EvaluationRequest)` | `request: EvaluationRequest` |
| `POST /api/student/grades` | `student.grades(token, request: StudentCourseQueryRequest)` | `request: StudentCourseQueryRequest` |
| `POST /api/student/list_my_classroom_reservations` | `student.list_my_classroom_reservations(token, request: ClassroomReservationQueryRequest)` | `request: ClassroomReservationQueryRequest` |
| `POST /api/student/profile` | `student.profile(token)` | 无 |
| `POST /api/student/selected_courses` | `student.selected_courses(token, request: StudentCourseQueryRequest)` | `request: StudentCourseQueryRequest` |
| `POST /api/student/timetable` | `student.timetable(token, request: TimetableQueryRequest)` | `request: TimetableQueryRequest` |

## teacher

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/teacher/ai_summary` | `teacher.ai_summary(token, request: TeacherAiSummaryRequest)` | `request: TeacherAiSummaryRequest` |
| `POST /api/teacher/apply_classroom_reservation` | `teacher.apply_classroom_reservation(token, request: ClassroomReservationApplyRequest)` | `request: ClassroomReservationApplyRequest` |
| `POST /api/teacher/available_classrooms` | `teacher.available_classrooms(token, request: ClassroomAvailabilityRequest)` | `request: ClassroomAvailabilityRequest` |
| `POST /api/teacher/cancel_classroom_reservation` | `teacher.cancel_classroom_reservation(token, request: ClassroomReservationCancelRequest)` | `request: ClassroomReservationCancelRequest` |
| `POST /api/teacher/enter_grades` | `teacher.enter_grades(token, request: EnterGradesRequest)` | `request: EnterGradesRequest` |
| `POST /api/teacher/grade_statistics` | `teacher.grade_statistics(token, offering_id: int)` | `offering_id: int` |
| `POST /api/teacher/list_my_classroom_reservations` | `teacher.list_my_classroom_reservations(token, request: ClassroomReservationQueryRequest)` | `request: ClassroomReservationQueryRequest` |
| `POST /api/teacher/list_offerings` | `teacher.list_offerings(token, request: OfferingQueryRequest)` | `request: OfferingQueryRequest` |
| `POST /api/teacher/request_grade_change` | `teacher.request_grade_change(token, request: GradeChangeRequest)` | `request: GradeChangeRequest` |
| `POST /api/teacher/roster` | `teacher.roster(token, request: RosterQueryRequest)` | `request: RosterQueryRequest` |
| `POST /api/teacher/submit_grades` | `teacher.submit_grades(token, request: SubmitGradesRequest)` | `request: SubmitGradesRequest` |
| `POST /api/teacher/timetable` | `teacher.timetable(token, request: TimetableQueryRequest)` | `request: TimetableQueryRequest` |

## admin

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/admin/add_prerequisite` | `admin.add_prerequisite(token, request: AddPrerequisiteRequest)` | `request: AddPrerequisiteRequest` |
| `POST /api/admin/assign_class_courses` | `admin.assign_class_courses(token, request: ClassCourseAssignmentRequest)` | `request: ClassCourseAssignmentRequest` |
| `POST /api/admin/assign_counselor` | `admin.assign_counselor(token, request: AssignCounselorRequest)` | `request: AssignCounselorRequest` |
| `POST /api/admin/assign_offering_teacher` | `admin.assign_offering_teacher(token, request: AssignOfferingTeacherRequest)` | `request: AssignOfferingTeacherRequest` |
| `POST /api/admin/change_student_class` | `admin.change_student_class(token, request: ChangeStudentClassRequest)` | `request: ChangeStudentClassRequest` |
| `POST /api/admin/classroom_timetable` | `admin.classroom_timetable(token, request: ClassroomTimetableRequest)` | `request: ClassroomTimetableRequest` |
| `POST /api/admin/course_saturation` | `admin.course_saturation(token, request: SemesterReportRequest)` | `request: SemesterReportRequest` |
| `POST /api/admin/create_account` | `admin.create_account(token, request: CreateAccountRequest)` | `request: CreateAccountRequest` |
| `POST /api/admin/create_class` | `admin.create_class(token, request: CreateClassRequest)` | `request: CreateClassRequest` |
| `POST /api/admin/create_classroom` | `admin.create_classroom(token, request: CreateClassroomRequest)` | `request: CreateClassroomRequest` |
| `POST /api/admin/create_college` | `admin.create_college(token, request: CreateCollegeRequest)` | `request: CreateCollegeRequest` |
| `POST /api/admin/create_counselor` | `admin.create_counselor(token, request: CreateCounselorRequest)` | `request: CreateCounselorRequest` |
| `POST /api/admin/create_course` | `admin.create_course(token, request: CreateCourseRequest)` | `request: CreateCourseRequest` |
| `POST /api/admin/create_major` | `admin.create_major(token, request: CreateMajorRequest)` | `request: CreateMajorRequest` |
| `POST /api/admin/create_offering` | `admin.create_offering(token, request: CreateOfferingRequest)` | `request: CreateOfferingRequest` |
| `POST /api/admin/create_person` | `admin.create_person(token, request: CreatePersonRequest)` | `request: CreatePersonRequest` |
| `POST /api/admin/create_role` | `admin.create_role(token, request: CreateRoleRequest)` | `request: CreateRoleRequest` |
| `POST /api/admin/create_schedule` | `admin.create_schedule(token, request: CreateScheduleRequest)` | `request: CreateScheduleRequest` |
| `POST /api/admin/create_semester` | `admin.create_semester(token, request: CreateSemesterRequest)` | `request: CreateSemesterRequest` |
| `POST /api/admin/create_student` | `admin.create_student(token, request: CreateStudentRequest)` | `request: CreateStudentRequest` |
| `POST /api/admin/create_teacher` | `admin.create_teacher(token, request: CreateTeacherRequest)` | `request: CreateTeacherRequest` |
| `POST /api/admin/enrollment_report` | `admin.enrollment_report(token, request: SemesterReportRequest)` | `request: SemesterReportRequest` |
| `POST /api/admin/export_csv` | `admin.export_csv(token, request: CsvExportRequest)` | `request: CsvExportRequest` |
| `POST /api/admin/export_report` | `admin.export_report(token, request: ReportExportRequest)` | `request: ReportExportRequest` |
| `POST /api/admin/get_account_access` | `admin.get_account_access(token, account_id: int)` | `account_id: int` |
| `POST /api/admin/get_class` | `admin.get_class(token, class_id: int)` | `class_id: int` |
| `POST /api/admin/get_course` | `admin.get_course(token, course_id: int)` | `course_id: int` |
| `POST /api/admin/get_current_semester` | `admin.get_current_semester(token)` | 无 |
| `POST /api/admin/get_offering` | `admin.get_offering(token, offering_id: int)` | `offering_id: int` |
| `POST /api/admin/get_offering_detail` | `admin.get_offering_detail(token, offering_id: int)` | `offering_id: int` |
| `POST /api/admin/get_person` | `admin.get_person(token, person_id: int)` | `person_id: int` |
| `POST /api/admin/get_semester` | `admin.get_semester(token, semester_id: int)` | `semester_id: int` |
| `POST /api/admin/get_student` | `admin.get_student(token, student_id: int)` | `student_id: int` |
| `POST /api/admin/get_student_affiliation` | `admin.get_student_affiliation(token, student_id: int)` | `student_id: int` |
| `POST /api/admin/get_student_profile` | `admin.get_student_profile(token, student_id: int)` | `student_id: int` |
| `POST /api/admin/grant_permission` | `admin.grant_permission(token, request: GrantPermissionRequest)` | `request: GrantPermissionRequest` |
| `POST /api/admin/grant_role` | `admin.grant_role(token, request: GrantRoleRequest)` | `request: GrantRoleRequest` |
| `POST /api/admin/import_csv` | `admin.import_csv(token, request: CsvImportRequest)` | `request: CsvImportRequest` |
| `POST /api/admin/import_csv_archive` | `admin.import_csv_archive(token, request: CsvArchiveImportRequest)` | `request: CsvArchiveImportRequest` |
| `POST /api/admin/list_accounts` | `admin.list_accounts(token, request: AccountQueryRequest)` | `request: AccountQueryRequest` |
| `POST /api/admin/list_audit` | `admin.list_audit(token, request: AuditQueryRequest)` | `request: AuditQueryRequest` |
| `POST /api/admin/list_class_course_assignments` | `admin.list_class_course_assignments(token, request: ClassCourseAssignmentQueryRequest)` | `request: ClassCourseAssignmentQueryRequest` |
| `POST /api/admin/list_classes` | `admin.list_classes(token, request: ClassQueryRequest)` | `request: ClassQueryRequest` |
| `POST /api/admin/list_classroom_reservations` | `admin.list_classroom_reservations(token, request: ClassroomReservationQueryRequest)` | `request: ClassroomReservationQueryRequest` |
| `POST /api/admin/list_classrooms` | `admin.list_classrooms(token, request: ClassroomQueryRequest)` | `request: ClassroomQueryRequest` |
| `POST /api/admin/list_colleges` | `admin.list_colleges(token, request: CollegeQueryRequest)` | `request: CollegeQueryRequest` |
| `POST /api/admin/list_counselor_assignments` | `admin.list_counselor_assignments(token, class_id: int)` | `class_id: int` |
| `POST /api/admin/list_counselors` | `admin.list_counselors(token, request: CounselorQueryRequest)` | `request: CounselorQueryRequest` |
| `POST /api/admin/list_courses` | `admin.list_courses(token, request: CourseQueryRequest)` | `request: CourseQueryRequest` |
| `POST /api/admin/list_csv_datasets` | `admin.list_csv_datasets(token)` | 无 |
| `POST /api/admin/list_grade_changes` | `admin.list_grade_changes(token, request: GradeChangeQueryRequest)` | `request: GradeChangeQueryRequest` |
| `POST /api/admin/list_majors` | `admin.list_majors(token, request: MajorQueryRequest)` | `request: MajorQueryRequest` |
| `POST /api/admin/list_offering_teachers` | `admin.list_offering_teachers(token, offering_id: int)` | `offering_id: int` |
| `POST /api/admin/list_offerings` | `admin.list_offerings(token, request: OfferingQueryRequest)` | `request: OfferingQueryRequest` |
| `POST /api/admin/list_permissions` | `admin.list_permissions(token)` | 无 |
| `POST /api/admin/list_persons` | `admin.list_persons(token, request: PersonQueryRequest)` | `request: PersonQueryRequest` |
| `POST /api/admin/list_prerequisites` | `admin.list_prerequisites(token, course_id: int)` | `course_id: int` |
| `POST /api/admin/list_registration_requests` | `admin.list_registration_requests(token, request: RegistrationQueryRequest)` | `request: RegistrationQueryRequest` |
| `POST /api/admin/list_role_requests` | `admin.list_role_requests(token, request: RoleRequestQueryRequest)` | `request: RoleRequestQueryRequest` |
| `POST /api/admin/list_roles` | `admin.list_roles(token)` | 无 |
| `POST /api/admin/list_schedules` | `admin.list_schedules(token, offering_id: int)` | `offering_id: int` |
| `POST /api/admin/list_semesters` | `admin.list_semesters(token, request: SemesterQueryRequest)` | `request: SemesterQueryRequest` |
| `POST /api/admin/list_student_memberships` | `admin.list_student_memberships(token, student_id: int)` | `student_id: int` |
| `POST /api/admin/list_students` | `admin.list_students(token, request: StudentQueryRequest)` | `request: StudentQueryRequest` |
| `POST /api/admin/list_teachers` | `admin.list_teachers(token, request: TeacherQueryRequest)` | `request: TeacherQueryRequest` |
| `POST /api/admin/lock_grades` | `admin.lock_grades(token, request: OfferingGradeActionRequest)` | `request: OfferingGradeActionRequest` |
| `POST /api/admin/publish_grades` | `admin.publish_grades(token, request: OfferingGradeActionRequest)` | `request: OfferingGradeActionRequest` |
| `POST /api/admin/reset_password` | `admin.reset_password(token, request: ResetPasswordRequest)` | `request: ResetPasswordRequest` |
| `POST /api/admin/review_classroom_reservation` | `admin.review_classroom_reservation(token, request: ClassroomReservationReviewRequest)` | `request: ClassroomReservationReviewRequest` |
| `POST /api/admin/review_grade_change` | `admin.review_grade_change(token, request: GradeChangeReviewRequest)` | `request: GradeChangeReviewRequest` |
| `POST /api/admin/review_registration` | `admin.review_registration(token, request: RegistrationReviewRequest)` | `request: RegistrationReviewRequest` |
| `POST /api/admin/review_role_request` | `admin.review_role_request(token, request: RoleRequestReviewRequest)` | `request: RoleRequestReviewRequest` |
| `POST /api/admin/revoke_permission` | `admin.revoke_permission(token, request: GrantPermissionRequest)` | `request: GrantPermissionRequest` |
| `POST /api/admin/revoke_role` | `admin.revoke_role(token, request: GrantRoleRequest)` | `request: GrantRoleRequest` |
| `POST /api/admin/room_utilization` | `admin.room_utilization(token, request: RoomUtilizationReportRequest)` | `request: RoomUtilizationReportRequest` |
| `POST /api/admin/set_account_status` | `admin.set_account_status(token, request: AccountStatusRequest)` | `request: AccountStatusRequest` |
| `POST /api/admin/set_current_semester` | `admin.set_current_semester(token, request: SetCurrentSemesterRequest)` | `request: SetCurrentSemesterRequest` |
| `POST /api/admin/teacher_teaching_report` | `admin.teacher_teaching_report(token, request: TeacherReportRequest)` | `request: TeacherReportRequest` |
| `POST /api/admin/teacher_workload` | `admin.teacher_workload(token, request: TeacherReportRequest)` | `request: TeacherReportRequest` |
| `POST /api/admin/top_courses` | `admin.top_courses(token, request: TopCoursesRequest)` | `request: TopCoursesRequest` |
| `POST /api/admin/update_offering_status` | `admin.update_offering_status(token, request: UpdateOfferingStatusRequest)` | `request: UpdateOfferingStatusRequest` |
| `POST /api/admin/update_person` | `admin.update_person(token, request: UpdatePersonRequest)` | `request: UpdatePersonRequest` |
| `POST /api/admin/update_semester_status` | `admin.update_semester_status(token, request: UpdateSemesterStatusRequest)` | `request: UpdateSemesterStatusRequest` |
| `POST /api/admin/update_student_status` | `admin.update_student_status(token, request: UpdateStudentStatusRequest)` | `request: UpdateStudentStatusRequest` |

## counselor

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/counselor/ai_summary` | `counselor.ai_summary(token, request: CounselorAiSummaryRequest)` | `request: CounselorAiSummaryRequest` |
| `POST /api/counselor/apply_classroom_reservation` | `counselor.apply_classroom_reservation(token, request: ClassroomReservationApplyRequest)` | `request: ClassroomReservationApplyRequest` |
| `POST /api/counselor/available_classrooms` | `counselor.available_classrooms(token, request: ClassroomAvailabilityRequest)` | `request: ClassroomAvailabilityRequest` |
| `POST /api/counselor/cancel_classroom_reservation` | `counselor.cancel_classroom_reservation(token, request: ClassroomReservationCancelRequest)` | `request: ClassroomReservationCancelRequest` |
| `POST /api/counselor/class_grade_statistics` | `counselor.class_grade_statistics(token, request: ClassStatisticsRequest)` | `request: ClassStatisticsRequest` |
| `POST /api/counselor/class_report` | `counselor.class_report(token, request: ClassReportRequest)` | `request: ClassReportRequest` |
| `POST /api/counselor/list_class_students` | `counselor.list_class_students(token, class_id: int, page: PageRequest)` | `class_id: int`<br>`page: PageRequest` |
| `POST /api/counselor/list_classes` | `counselor.list_classes(token, request: ClassQueryRequest)` | `request: ClassQueryRequest` |
| `POST /api/counselor/list_my_classroom_reservations` | `counselor.list_my_classroom_reservations(token, request: ClassroomReservationQueryRequest)` | `request: ClassroomReservationQueryRequest` |
| `POST /api/counselor/scholarship_candidates` | `counselor.scholarship_candidates(token, request: ScholarshipCandidateRequest)` | `request: ScholarshipCandidateRequest` |
| `POST /api/counselor/warning_students` | `counselor.warning_students(token, request: ClassWarningRequest)` | `request: ClassWarningRequest` |

## reporting

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/reporting/course_saturation` | `reporting.course_saturation(token, request: SemesterReportRequest)` | `request: SemesterReportRequest` |
| `POST /api/reporting/enrollment_report` | `reporting.enrollment_report(token, request: SemesterReportRequest)` | `request: SemesterReportRequest` |
| `POST /api/reporting/export_report` | `reporting.export_report(token, request: ReportExportRequest)` | `request: ReportExportRequest` |
| `POST /api/reporting/room_utilization` | `reporting.room_utilization(token, request: RoomUtilizationReportRequest)` | `request: RoomUtilizationReportRequest` |
| `POST /api/reporting/teacher_teaching_report` | `reporting.teacher_teaching_report(token, request: TeacherReportRequest)` | `request: TeacherReportRequest` |
| `POST /api/reporting/teacher_workload` | `reporting.teacher_workload(token, request: TeacherReportRequest)` | `request: TeacherReportRequest` |
| `POST /api/reporting/top_courses` | `reporting.top_courses(token, request: TopCoursesRequest)` | `request: TopCoursesRequest` |

## system

| HTTP 路由 | Python 调用 | 请求体参数 |
| --- | --- | --- |
| `POST /api/system/get_ai_config` | `system.get_ai_config(token)` | 无 |
| `POST /api/system/health` | `system.health(token)` | 无 |
| `POST /api/system/list_backups` | `system.list_backups(token)` | 无 |
| `POST /api/system/list_cleanup_batches` | `system.list_cleanup_batches(token, request: CleanupBatchQueryRequest)` | `request: CleanupBatchQueryRequest` |
| `POST /api/system/list_configs` | `system.list_configs(token)` | 无 |
| `POST /api/system/list_export_tasks` | `system.list_export_tasks(token, request: ExportTaskQueryRequest)` | `request: ExportTaskQueryRequest` |
| `POST /api/system/list_thresholds` | `system.list_thresholds(token)` | 无 |
| `POST /api/system/recovery_state` | `system.recovery_state(token)` | 无 |
| `POST /api/system/restore_backup` | `system.restore_backup(token, request: RestoreRequest)` | `request: RestoreRequest` |
| `POST /api/system/run_cleanup` | `system.run_cleanup(token, request: CleanupRequest)` | `request: CleanupRequest` |
| `POST /api/system/set_ai_config` | `system.set_ai_config(token, request: SetAiServiceConfigRequest)` | `request: SetAiServiceConfigRequest` |
| `POST /api/system/set_config` | `system.set_config(token, request: SetConfigRequest)` | `request: SetConfigRequest` |
| `POST /api/system/set_threshold` | `system.set_threshold(token, request: SetThresholdRequest)` | `request: SetThresholdRequest` |
| `POST /api/system/test_ai_config` | `system.test_ai_config(token)` | 无 |
| `POST /api/system/trigger_backup` | `system.trigger_backup(token, request: BackupRequest)` | `request: BackupRequest` |
| `POST /api/system/verify_backup` | `system.verify_backup(token, request: VerifyBackupRequest)` | `request: VerifyBackupRequest` |

## 路由汇总

| 门面 | 公开方法数 |
| --- | --- |
| `auth` | 7 |
| `student` | 14 |
| `teacher` | 12 |
| `admin` | 84 |
| `counselor` | 11 |
| `reporting` | 7 |
| `system` | 16 |

辅助接口：

| HTTP 路由 | 说明 |
| --- | --- |
| `GET /health` | 后端 WKGDB 健康、恢复状态、限额与 capabilities |
| `GET /api/routes` | 机器可读的门面、方法、参数元数据 |
| `GET /api/csv/datasets` | CSV 数据集元数据 |
| `GET /api/csv/export/{dataset}` | 下载 CSV；`?template=1` 只导出表头 |
| `POST /api/csv/import/{dataset}` | 上传 CSV 文件；`?mode=skip_existing` 或 `fail_existing` |
| `POST /api/csv/import-archive` | 上传 ZIP 压缩包；`?mode=skip_existing` 或 `fail_existing` |
