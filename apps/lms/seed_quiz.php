<?php
// Adds 5 multiple-choice questions to quiz "Short Quiz" in TB101 using Moodle's production
// question-bank API (the test generator needs PHPUnit, which the production image lacks).
define('CLI_SCRIPT', true);
require('/bitnami/moodle/config.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');
require_once($CFG->dirroot . '/question/editlib.php');
\core\session\manager::set_user(get_admin());
$course = $DB->get_record('course', ['shortname' => 'TB101'], '*', MUST_EXIST);
$quiz = $DB->get_record('quiz', ['course' => $course->id, 'name' => 'Short Quiz'], '*', MUST_EXIST);
$cm = get_coursemodule_from_instance('quiz', $quiz->id);
$quiz->cmid = $cm->id;
if ($DB->count_records('quiz_slots', ['quizid' => $quiz->id]) >= 5) { echo "quiz already has questions\n"; exit(0); }
$ctx = context_module::instance($cm->id);
$cat = question_make_default_categories([$ctx]);
$qtype = question_bank::get_qtype('multichoice');
$fb = ['text' => '', 'format' => FORMAT_HTML];
for ($q = 1; $q <= 5; $q++) {
    $question = (object)['category' => $cat->id, 'qtype' => 'multichoice', 'createdby' => get_admin()->id];
    $form = (object)[
        'category' => "{$cat->id},{$ctx->id}", 'name' => "Q$q", 'idnumber' => '', 'status' => 'ready',
        'questiontext' => ['text' => "Testbed question $q: which option is correct?", 'format' => FORMAT_HTML],
        'generalfeedback' => $fb, 'defaultmark' => 1, 'penalty' => 0.3333333,
        'single' => 1, 'shuffleanswers' => 0, 'answernumbering' => 'abc', 'showstandardinstruction' => 0,
        'answer' => [['text' => 'Option A', 'format' => FORMAT_HTML], ['text' => 'Option B', 'format' => FORMAT_HTML],
                     ['text' => 'Option C', 'format' => FORMAT_HTML], ['text' => 'Option D', 'format' => FORMAT_HTML]],
        'fraction' => ['1.0', '0.0', '0.0', '0.0'], 'feedback' => [$fb, $fb, $fb, $fb],
        'correctfeedback' => $fb, 'partiallycorrectfeedback' => $fb, 'incorrectfeedback' => $fb, 'shownumcorrect' => 0,
    ];
    $saved = $qtype->save_question($question, $form);
    quiz_add_quiz_question($saved->id, $quiz);
}
quiz_update_sumgrades($quiz);
echo "quiz {$quiz->id} (cmid {$cm->id}) now has " . $DB->count_records('quiz_slots', ['quizid' => $quiz->id]) . " questions\n";
