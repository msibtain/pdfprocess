<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Remove Text from PDF</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet"
        integrity="sha384-sRIl4kxILFvY47J16cr9ZwB07vP4J8+LH7qKQnuqkuIAvNWLzeN8tE5YBujZqJLB" crossorigin="anonymous">
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"
        integrity="sha384-FKyoEForCGlyvwx9Hj09JcYn3nv7wiPVlz7YYwJrWVcXK/BmnVDxM+D2scQbITxI"
        crossorigin="anonymous"></script>
</head>

<body>

    <div class="container">
        <div class="row mt-3 mb-3">
            <div class="col-md-12">
                <?php
                include('function.php');
                require_once('lib/fpdi/vendor/autoload.php');

                # Top Travel Trip PDF processing;
                if (isset($_FILES['pdf_file']) && $_FILES['pdf_file']['error'] == 0 && isset($_POST['pdf_type']) && $_POST['pdf_type'] == '1') {
                    include('top-travel-trip.php');
                }

                # My Trip PDF processing;
                if (isset($_FILES['pdf_file']) && $_FILES['pdf_file']['error'] == 0 && isset($_POST['pdf_type']) && $_POST['pdf_type'] == '2') {
                    include('my-trip.php');
                }

                # Your Trip PDF processing;
                if (isset($_FILES['pdf_file']) && $_FILES['pdf_file']['error'] == 0 && isset($_POST['pdf_type']) && $_POST['pdf_type'] == '3') {
                    include('your-trip.php');
                }

                # Emirates PDF processing;
                if (isset($_FILES['pdf_file']) && $_FILES['pdf_file']['error'] == 0 && isset($_POST['pdf_type']) && $_POST['pdf_type'] == '4') {
                    include('emirates.php');
                }

                # Air Arabic PDF processing;
                if (isset($_FILES['pdf_file']) && $_FILES['pdf_file']['error'] == 0 && isset($_POST['pdf_type']) && $_POST['pdf_type'] == '5') {
                    include('air-arabia.php');
                }

                ?>
            </div>
        </div>
    </div>
</body>

</html>