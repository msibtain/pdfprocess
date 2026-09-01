<?php
use setasign\Fpdi\Fpdi;

# Air Arabia PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

$customer_name = isset($_POST['customer_name']) ? $_POST['customer_name'] : 'Unknown';
$output_file = 'uploads/' . time() . '_' . $customer_name . '.pdf';

// Path to Python script
$script_path = __DIR__ . '/process_air_arabia.py';

$python_path = getPythonPath();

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
