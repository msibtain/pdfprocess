<?php

use setasign\Fpdi\Fpdi;

# Top Travel Trip PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

// Text strings to remove (can be multiple)
$texts_to_remove = [
    // "toptraveltrip.com",
    "Top Travel Trip Email",
    "https://www.toptraveltrip.com/flight/viewETicket"
];

$output_file = processTextRemoval($texts_to_remove, $pdf_file, $pdf_file_tmp, $_POST['customer_name'] ?? '');

$python_path = getPythonPath();


// Remove any line beginning with a specific prefix (e.g., "Copyrights")
// if (!empty($output_file)) {
//     $line_prefix = 'Copyrights';
//     $script_path = __DIR__ . '/replace_text_in_pdf.py';
//     $cmd = escapeshellarg($python_path) . ' ' .
//         escapeshellarg($script_path) . ' ' .
//         escapeshellarg($output_file) . ' ' .
//         escapeshellarg($output_file) . ' ' .
//         '--remove-line-prefix ' . escapeshellarg($line_prefix) . ' --debug';

//     $py_output = [];
//     $py_rc = 0;
//     exec($cmd . ' 2>&1', $py_output, $py_rc);
//     $py_json = implode("\n", $py_output);
//     $py_result = json_decode($py_json, true);

//     if (!($py_rc === 0 && $py_result && !empty($py_result['success']))) {
//         echo "<div class='alert alert-warning'>";
//         echo "<strong>Warning:</strong> Line removal failed or returned no success flag.";
//         echo "<details><summary>Details</summary><pre>" . htmlspecialchars($py_json) . "</pre></details>";
//         echo "</div>";
//     }
// }


$script_path = __DIR__ . '/process_top_travel_trip.py';

$cmd = escapeshellarg($python_path) . ' ' .
	escapeshellarg($script_path) . ' ' .
	escapeshellarg(__DIR__ . '/' . $output_file) . ' ' .
	escapeshellarg(__DIR__ . '/' . $output_file);

if ($output_file != false) {
    # using Fpdi to clean more texts;
    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    for ($i = 1; $i <= $pageCount; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        // Remove Top left date and time
        $pdf->SetFillColor(255, 255, 255);
        $pdf->Rect(0, 0, 35, 10, 'F');

        if ($i == 1) {
            // Remove text "Agency: ROOP TRAVEL AND TOURISM"
            $pdf->Rect(14, 40, 70, 8, 'F');

            // Remove phone and email text and icon
            $pdf->Rect(70, 24, 132, 8, 'F');

            // Remove Agent Name and Client Name
            // $pdf->SetFillColor(0, 0, 0);
            $pdf->Rect(110, 72, 88, 15, 'F');
        }

        // Remove Page Number
        $pdf->Rect(189, 270, 20, 5, 'F');


    }
    $pdf->Output($output_file, 'F');

    echo "<a href='$output_file' class='btn btn-primary btn-lg' download><i class='fa fa-download'></i> Download Cleaned PDF</a> ";
    echo "<a href='index.php' class='btn btn-default'>Process Another File</a>";
    echo "</div>";
} else {
    echo "<div class='container-fluid'>";
    echo "<div class='alert alert-danger'>";
    echo "<h4>Error: Failed to process PDF</h4>";

    if ($result && isset($result['message'])) {
        echo "<p>" . htmlspecialchars($result['message']) . "</p>";
    }

    // Show Python debug info
    echo "<div class='alert alert-warning'>";
    echo "<h5>Python Configuration:</h5>";
    echo "<ul>";
    echo "<li>Python path: <code>" . htmlspecialchars($debug_python_info['python_path']) . "</code></li>";
    echo "<li>File exists: " . $debug_python_info['python_exists'] . "</li>";
    echo "<li>Is executable: " . $debug_python_info['python_executable'] . "</li>";
    echo "</ul>";
    echo "<details><summary>Full command (click to expand)</summary><pre>";
    echo htmlspecialchars($debug_python_info['command']);
    echo "</pre></details>";
    echo "</div>";

    if ($result && isset($result['debug_info']['traceback'])) {
        echo "<details><summary>Python error details (click to expand)</summary><pre>";
        echo htmlspecialchars($result['debug_info']['traceback']);
        echo "</pre></details>";
    } else {
        echo "<details><summary>Raw output (click to expand)</summary><pre>";
        echo htmlspecialchars($json_output);
        echo "</pre></details>";
    }

    // Check if PyMuPDF is installed
    $check_pymupdf = shell_exec($python_path . " -c \"import fitz; print('PyMuPDF installed')\" 2>&1");
    echo "<div class='alert alert-info'>";
    echo "<h5>PyMuPDF Status:</h5>";
    echo "<pre>" . htmlspecialchars($check_pymupdf) . "</pre>";
    if (strpos($check_pymupdf, 'PyMuPDF installed') === false) {
        echo "<p class='text-danger'>⚠️ PyMuPDF is not installed. Install it with:</p>";
        echo "<pre>pip install PyMuPDF</pre>";
    }
    echo "</div>";

    echo "</div>";
    echo "<a href='index.php' class='btn btn-default'>Try Again</a>";
    echo "</div>";
}

