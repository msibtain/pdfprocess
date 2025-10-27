<?php

use setasign\Fpdi\Fpdi;

# My Trip PDF processing;

$pdf_file = $_FILES['pdf_file']['name'];
$pdf_file_tmp = $_FILES['pdf_file']['tmp_name'];

$texts_to_remove = [
    "My Trip",
    "SATGURU TRAVEL AND TOURI",
    "SATGURU TRAVEL AND TOURISM",
    "902 Dubai Pearl Building Opp Hsbc",
    "Dubai,",
    "United Arab Emirates",
    "Phone",
    "971 4 5561010",
    // "©2025 Travelport."
];

$output_file = processTextRemoval($texts_to_remove, $pdf_file, $pdf_file_tmp, $_POST['customer_name'] ?? '');

if ($output_file != false) 
{
    $pdf = new Fpdi();
    $pdf->setSourceFile($output_file);
    $pageCount = $pdf->setSourceFile($output_file);
    for ($i = 1; $i <= $pageCount; $i++) {
        $tpl = $pdf->importPage($i);
        $pdf->AddPage();
        $pdf->useTemplate($tpl);

        // Remove blue bar and gray box
        $pdf->SetFillColor(255, 255, 255);
        $pdf->Rect(0, 0, 210, 40, 'F');

        if ($i == 1) 
        {
            # add rooptravel logo;
            $pdf->Image('pdf-images/rooptravel_logo.png', 10, 5, 30, 25);

            # add pnr and customer name;
            $pdf->SetFont('Arial', 'B', 10);
            $pdf->SetTextColor(0, 0, 0);
            $pdf->Text(10, 37, "Booking Confirmation Number: " . $_POST['pnr'] ?? '');
            $pdf->Text(10, 42, $_POST['customer_name'] ?? '');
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