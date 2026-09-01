<?php
use setasign\Fpdi\Fpdi;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

// Resolve customer name safely
$customer_name = isset($_POST['customer_name']) && $_POST['customer_name'] !== '' ? $_POST['customer_name'] : 'Unknown';

// Ensure uploads directory exists
if (!is_dir('uploads')) {
	@mkdir('uploads', 0775, true);
}

// Build output file path (processed)
$output_file = 'uploads/' . time() . '_' . $customer_name . '.pdf';

// Move the uploaded file to a stable temporary location inside uploads
$original_upload_path = 'uploads/' . time() . '_orig_' . basename($pdf_file);
if (!@move_uploaded_file($pdf_file_tmp, $original_upload_path)) {
	echo "<div class='container-fluid'>";
	echo "<div class='alert alert-danger'>";
	echo "<h4>Error: Could not save uploaded file</h4>";
	echo "</div>";
	echo "<a href='index.php' class='btn btn-default'>Try Again</a>";
	echo "</div>";
	exit;
}

// Python execution
$python_path = getPythonPath();
$script_path = __DIR__ . '/process_indigo.py';

$cmd = escapeshellarg($python_path) . ' ' .
	escapeshellarg($script_path) . ' ' .
	escapeshellarg(__DIR__ . '/' . $original_upload_path) . ' ' .
	escapeshellarg(__DIR__ . '/' . $output_file);

$output_lines = [];
$return_code = 0;
exec($cmd . ' 2>&1', $output_lines, $return_code);

if ($return_code === 0 && file_exists($output_file) && filesize($output_file) > 0) {

    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    for ($i = 1; $i <= $pageCount; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        # remove date and time from header
        $pdf->SetFillColor(255, 255, 255);
        $pdf->Rect(5, 5, 180, 10, 'F');

        # remove footer text
        $pdf->SetFillColor(255, 255, 255);
        $pdf->Rect(5, 285, 200, 10, 'F');

    }
    $pdf->Output($output_file, 'F');

    echo "<div class='container-fluid'>";
	echo "<div class='alert alert-success'>";
	echo "<h4>PDF Processed Successfully!</h4>";
	echo "</div>";
    echo "</div>";

	echo "<a href='$output_file' class='btn btn-primary btn-lg' download><i class='fa fa-download'></i> Download Cleaned PDF</a> ";
	echo "<a href='index.php' class='btn btn-default'>Process Another File</a>";
    unlink($original_upload_path);
} else {
	echo "<div class='container-fluid'>";
	echo "<div class='alert alert-danger'>";
	echo "<h4>Error: Failed to process PDF</h4>";
	echo "<p><small>Command:</small> " . htmlspecialchars($cmd) . "</p>";
	echo "<pre>" . htmlspecialchars(implode("\n", $output_lines)) . "</pre>";
	echo "</div>";
	echo "<a href='index.php' class='btn btn-default'>Try Again</a>";
	echo "</div>";
}
