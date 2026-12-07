<?php
// Seed Moodle for the LMS workload (run inside the app container with Moodle's PHP CLI).
// Creates: 200 students (student001..student200 / Student#2026), course TB101 with an
// assignment accepting file submissions and an (empty) quiz; run seed_quiz.php next. Deterministic.
define('CLI_SCRIPT', true);
require('/bitnami/moodle/config.php');
require_once($CFG->libdir . '/testing/generator/lib.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
\core\session\manager::set_user(get_admin());
$gen = new testing_data_generator();
if ($DB->record_exists('course', ['shortname' => 'TB101'])) { echo "already seeded\n"; exit(0); }
$course = $gen->create_course(['fullname' => 'Testbed Course 101', 'shortname' => 'TB101']);
for ($i = 1; $i <= 200; $i++) {
    $u = $gen->create_user(['username' => sprintf('student%03d', $i), 'password' => 'Student#2026',
                            'email' => sprintf('student%03d@lms.tb', $i), 'firstname' => 'Student', 'lastname' => sprintf('%03d', $i)]);
    $gen->enrol_user($u->id, $course->id, 'student');
}
$assign = $gen->create_module('assign', ['course' => $course->id, 'name' => 'Upload Assignment',
    'assignsubmission_file_enabled' => 1, 'assignsubmission_file_maxfiles' => 1,
    'assignsubmission_file_maxsizebytes' => 2097152, 'assignsubmission_onlinetext_enabled' => 0,
    'submissiondrafts' => 0, 'duedate' => 0, 'allowsubmissionsfromdate' => 0]);
$quiz = $gen->create_module('quiz', ['course' => $course->id, 'name' => 'Short Quiz', 'questionsperpage' => 0, 'attempts' => 0, 'grade' => 5]);
// Questions are added by seed_quiz.php (the test question generator needs PHPUnit).
echo "seeded course={$course->id} assign_cmid={$assign->cmid} quiz_cmid={$quiz->cmid}\n";
