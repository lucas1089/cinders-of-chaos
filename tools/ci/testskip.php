<?php
/**
 * The one way a PHP test leaves a part out: the rules of tools/ci/testskip.py (docs/CI.md "Skipped tests").
 * chaos_test_skip($key, $what): on CI the test fails unless tools/ci/allowed_skips.tsv has the row (test, key); else it
 * prints "SKIPPED test [key]: what" and the test ends with a PARTIAL line.
 */
function chaos_test_skip(string $key, string $what): void {
	static $left = array();
	if (isset($left[$key])) {
		return;
	}
	$root = dirname(__DIR__, 2);
	$test = str_replace('\\', '/', substr((string)realpath($_SERVER['SCRIPT_FILENAME']), strlen($root) + 1));
	if ((string)getenv('CI') !== '') {
		$why = null;
		foreach (file(__DIR__ . '/allowed_skips.tsv', FILE_IGNORE_NEW_LINES) as $line) {
			$row = explode("\t", rtrim($line, "\r"));
			if (count($row) === 3 && $row[0] === $test && $row[1] === $key) {
				$why = $row[2];
			}
		}
		if ($why === null) {
			fwrite(STDERR, "SKIP REFUSED: $test needs $key for $what. Install it in the job of ci.yml, or give the part a row in "
				. "tools/ci/allowed_skips.tsv (docs/CI.md \"Skipped tests\").\n");
			exit(1);
		}
		$what .= ': ' . $why;
	}
	$text = "SKIPPED $test [$key]: $what";
	echo $text, "\n";
	$summary = (string)getenv('GITHUB_STEP_SUMMARY');
	if ((string)getenv('CI') !== '' && $summary !== '') {
		file_put_contents($summary, "- $text\n", FILE_APPEND);
	}
	if ($left === array()) {
		// a line that ends in OK or passed reads PARTIAL from here on, and the last line says so once more
		ob_start(function ($text) {
			return preg_replace('/\b(?:OK|ok|passed|PASSED)\b(?=[.!]?[ \t]*(?:\([^()\n]*\))?[ \t]*$)/m', 'PARTIAL', $text);
		}, 1);
		register_shutdown_function(function () use ($test) {
			echo "PARTIAL: $test left out a part\n";
		});
	}
	$left[$key] = true;
}
