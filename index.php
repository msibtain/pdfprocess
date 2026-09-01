<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Remove Text from PDF</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet" integrity="sha384-sRIl4kxILFvY47J16cr9ZwB07vP4J8+LH7qKQnuqkuIAvNWLzeN8tE5YBujZqJLB" crossorigin="anonymous">
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js" integrity="sha384-FKyoEForCGlyvwx9Hj09JcYn3nv7wiPVlz7YYwJrWVcXK/BmnVDxM+D2scQbITxI" crossorigin="anonymous"></script>
</head>
<body>


<?php 
// include('includes.php'); 

?>
<div class="container">
    <div class="row mt-3">
        <div class="col-md-12">
            <h2>Process PDF</h2>
            <p class="text-muted">Upload a PDF file and chose the PDF Type to process:</p>
        </div>
    </div>

    <div class="row">
        <div class="col-md-12">
            <form action="read-pdf.process.php" method="post" enctype="multipart/form-data">
                <div class="row">
                    <div class="col-md-12">

                        <div class="form-group mb-3">
                            <label for="pdf_file">PDF File</label>
                            <input type="file" class="form-control" id="pdf_file" name="pdf_file" accept=".pdf" required>
                            <small class="form-text text-muted">Select a PDF file to process</small>
                        </div>

                        <div class="form-group mb-3">
                            <label for="texts_to_remove">PDF Type</label>
                            <select class="form-select" id="pdf_type" name="pdf_type">
                                <option value="top-travel-trip.php">Top Travel Trip</option>
                                <option value="my-trip.php">My Trip</option>
                                <option value="your-trip.php">Your Trip</option>
                                <option value="emirates.php">Emirates</option>
                                <option value="air-arabia.php">Air Arabia</option>
                                <option value="indigo.php">IndiGo</option>
                                <option value="spicejet.php">Spicejet</option>
                                <option value="air-india-express.php">Air India Express</option>
                                <option value="air-india.php">Air India</option>
                            </select>
                        </div>

                        <div class="form-group mb-3">
                            <label for="texts_to_remove">PNR</label>
                            <input type="text" class="form-control" id="pnr" name="pnr" placeholder="Enter PNR">
                        </div>

                        <div class="form-group mb-3">
                            <label for="texts_to_remove">Customer Name</label>
                            <input type="text" class="form-control" id="customer_name" name="customer_name" placeholder="Enter Customer Name">
                        </div>

                        <button type="submit" class="btn btn-primary">
                            <i class="fa fa-magic"></i> Process PDF
                        </button>
                    </div>
                </div>
            </form>
        </div>
    </div>
</div>


</body>
</html>