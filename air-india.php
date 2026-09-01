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
$script_path = __DIR__ . '/process_air_india.py';

$cmd = escapeshellarg($python_path) . ' ' .
	escapeshellarg($script_path) . ' ' .
	escapeshellarg(__DIR__ . '/' . $original_upload_path) . ' ' .
	escapeshellarg(__DIR__ . '/' . $output_file);

$output_lines = [];
$return_code = 0;
exec($cmd . ' 2>&1', $output_lines, $return_code);

// Parse page numbers for 'Fare Details' from Python output
$fare_pages_text = '';
$electronic_ticket_positions = [];
foreach ($output_lines as $line) {
    if (preg_match('/FARE_DETAILS_PAGES\s*:\s*(\[[^\]]*\])/', $line, $m)) {
        $fare_pages_text = $m[1];
        // do not break; we may also have ELECTRONIC_TICKET_Y lines
        continue;
    }
    // Parse lines like: ELECTRONIC_TICKET_Y:{"page":1,"y":123.45 }
    if (preg_match('/^ELECTRONIC_TICKET_Y\s*:\s*\{\s*"page"\s*:\s*(\d+)\s*,\s*"y"\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\}\s*$/', trim($line), $m2)) {
        $p = (int)$m2[1];
        $y = (float)$m2[2];
        $electronic_ticket_positions[$p] = $y;
    }
}

$till_page_number = str_replace(['[', ']', ' '], '', $fare_pages_text);

// Output parsed ELECTRONIC TICKET Y positions (for visibility/testing)
$box_height = 0;
if (!empty($electronic_ticket_positions)) {
	$box_height = $electronic_ticket_positions[1];
	// echo $box_height; // debug
    // echo '<pre style="white-space:pre-wrap">ELECTRONIC_TICKET_Y: ' . htmlspecialchars(json_encode($electronic_ticket_positions)) . '</pre>';
}


if ($return_code === 0 && file_exists($output_file) && filesize($output_file) > 0) {

    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    for ($i = 1; $i <= $till_page_number; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

		if ($i == 1)
		{
			// Your first value
			$x = $box_height;
			// Apply the formula
			$y = 0.31746 * $x - 34.15;

			# remove Issuance Office details;
			$pdf->SetFillColor(255, 255, 255);
			$pdf->Rect(119, 39, 90, $y, 'F');

			

			// add Date of Booking;
			$pdf->SetFont('Arial', '', 11);
			$pdf->SetTextColor(1, 1, 1);
			$pdf->Text(119, 45, "Date of issue: " . date("dMY"));
		}
        

    }
    $pdf->Output($output_file, 'F');

    echo "<div class='container-fluid'>";
	echo "<div class='alert alert-success'>";
	echo "<h4>PDF Processed Successfully!</h4>";
	// if ($fare_pages_text !== '') {
	//     echo "<p><strong>\"Fare Details\" found on page(s):</strong> " . htmlspecialchars($fare_pages_text) . "</p>";
	// }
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
