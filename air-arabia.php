<?php
use setasign\Fpdi\Fpdi;

# Air Arabia PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

$customer_name = isset($_POST['customer_name']) ? $_POST['customer_name'] : 'Unknown';
$output_file = 'uploads/' . time() . '_' . $customer_name . '.pdf';

// Path to Python script
$script_path = __DIR__ . '/process_air_arabia.py';

// Detect OS and find Python
$is_windows = (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN');

$possible_python_paths = [];
if ($is_windows) {
    $possible_python_paths = [
        'C:\\Users\\Lenovo\\AppData\\Local\\Programs\\Python\\Python314\\python.exe',
        'python',
    ];
} else {
    $possible_python_paths = [
        __DIR__ . '/venv/bin/python3',
        '/usr/bin/python3',
        'python3',
        'python',
    ];
}

$python_path = null;
foreach ($possible_python_paths as $path) {
    $is_full_path = ($is_windows && preg_match('/^[A-Z]:\\\\/i', $path)) ||
        (!$is_windows && $path[0] == '/');

    if ($is_full_path && file_exists($path)) {
        $python_path = $path;
        break;
    }

    if ($is_windows) {
        $check = shell_exec("where " . escapeshellarg($path) . " 2>nul");
    } else {
        $check = shell_exec("which " . escapeshellarg($path) . " 2>/dev/null");
    }

    if (!empty($check)) {
        $python_path = trim(explode("\n", $check)[0]);
        break;
    }
}

if (!$python_path) {
    $python_path = $is_windows ? 'python' : 'python3';
}

// Build command to call Python script
if ($is_windows) {
    $cmd = '"' . $python_path . '" "' . $script_path . '" "' . $pdf_file_tmp . '" "' . $output_file . '"';
} else {
    $cmd = escapeshellarg($python_path) . " " .
           escapeshellarg($script_path) . " " .
           escapeshellarg($pdf_file_tmp) . " " .
           escapeshellarg($output_file);
}

// Execute the Python script
exec($cmd . ' 2>&1', $output, $return_code);

// Parse JSON output from Python script
$json_output = implode("\n", $output);
$result = json_decode($json_output, true);

if ($return_code == 0 && $result && $result['success']) {

    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);

    for ($i = 1; $i <= 1; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        if ($i == 1) {
            # remove Telephone and Fax info
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(133, 15, 57, 10, 'F');

            # remove Date of Issue
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(105, 54.3, 85, 8, 'F');

            # remove Fare Details section
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(93.5, 65, 105, 20, 'F');

            # remove TOTAL IN AED
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(76, 75, 50, 10, 'F');
        }

    }

    $pdf->Output($output_file, 'F');


    echo "<div class='alert alert-success'>";
    echo "<h4><i class='fa fa-check-circle'></i> PDF Processed Successfully!</h4>";
    echo "</div>";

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
    echo "</div>";
    echo "<a href='index.php' class='btn btn-default'>Try Again</a>";
    echo "</div>";
}
