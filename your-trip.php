<?php

use setasign\Fpdi\Fpdi;

# Your Trip PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

$texts_to_remove = [
    // "CheckMyTrip App",
    // "Baggage Info",
    "SATGURU TRAVELS & SERVICES",
    "3RD FLOOR LATIFA TOWER",
    "BESIDES CROWN PLAZA SHAIKH ZAYED",
    "ROAD",
    "AE-252150 DUBAI",
    "+971 4 5561010",
    "+9712349282",
    "support@toptraveltrip.com",
    "Telephone",
    "Fax",
    "Email"
];

$output_file = processTextRemoval($texts_to_remove, $pdf_file, $pdf_file_tmp, $_POST['customer_name'] ?? '');

if ($output_file != false) {
    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    for ($i = 1; $i <= $pageCount; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        if ($i == 1) {

            # remove checkmytrip app and baggage info text;
            $pdf->SetFillColor(1, 109, 184);
            $pdf->Rect(165, 20, 30, 12, 'F');

            # add agency name;
            $pdf->SetFont('Arial', 'B', 10);
            $pdf->SetTextColor(0, 0, 0);
            $pdf->Text(120, 41.5, "ROOP TRAVEL & TOURISM");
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

