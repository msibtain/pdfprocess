<?php
use setasign\Fpdi\Fpdi;

# Air Arabia PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

$texts_to_remove = [
    "UNKNOWNTEXT",
];

$output_file = processTextRemoval($texts_to_remove, $pdf_file, $pdf_file_tmp, $_POST['customer_name'] ?? '');

if ($output_file != false) {
    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    // for ($i = 1; $i <= $pageCount; $i++) 
    // We need only first page for Emirates PDF;
    for ($i = 1; $i <= 1; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        if ($i == 1) {
            # remove Issued by date etc info
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(103, 35, 57, 14, 'F');

            # Add Date text;
            $pdf->SetFont('Arial', '', 6);
            $pdf->SetTextColor(109, 109, 109);
            $pdf->Text(104, 37, "Date");
            $pdf->Text(104, 40, date("dMY"));

            # remove footer text;
            $pdf->SetFillColor(255, 255, 255);
            $pdf->Rect(5, 270, 200, 12, 'F');
        }

    }

    $pdf->Output($output_file, 'F');

    echo "<a href='$output_file' class='btn btn-primary btn-lg' download><i class='fa fa-download'></i> Download Cleaned PDF</a> ";
    echo "<a href='index.php' class='btn btn-default'>Process Another File</a>";
    echo "</div>";
} else {
    echo "<div class='container-fluid'>";
    echo "<div class='alert alert-danger'>";
    echo "<h4>Error: Failed to process PDF</h4>";
    echo "<p>" . htmlspecialchars($result['message']) . "</p>";
    echo "</div>";
    echo "<a href='index.php' class='btn btn-default'>Try Again</a>";
    echo "</div>";
}

