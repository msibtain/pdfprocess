<?php
// include('includes.php');
require_once('lib/fpdi/vendor/autoload.php');

use setasign\Fpdi\Fpdi;

function processTextRemoval($texts_to_remove, $pdf_file, $pdf_file_tmp, $customer_name = '')
{

    echo "<pre>";
    print_r($texts_to_remove);
    echo "</pre>";

    if (!$customer_name) {
        $customer_name = 'Unknown';
    }

    // Output file path
    $output_file = 'uploads/' . time() . '_' . $customer_name . '.pdf';

    // Paths - Auto-detect Python
    $script_path = __DIR__ . '/remove_text_from_pdf.py';

    // Detect OS
    $is_windows = (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN');

    // Try to find Python in common locations
    $possible_python_paths = [];

    if ($is_windows) {
        // Windows paths
        $possible_python_paths = [
            'C:\\Users\\Lenovo\\AppData\\Local\\Programs\\Python\\Python314\\python.exe',
            'C:\\Users\\Lenovo\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe',
            'C:\\Python314\\python.exe',
            'C:\\Python313\\python.exe',
            'C:\\Python312\\python.exe',
            'C:\\Python311\\python.exe',
            'C:\\Python310\\python.exe',
            'python',  // Try from PATH
        ];
    } else {
        // Unix/Linux/Mac paths
        $possible_python_paths = [
            __DIR__ . '/venv/bin/python3',  // Local virtual environment
            '/usr/bin/python3',              // Common Linux location
            '/usr/local/bin/python3',        // Alternative Linux location
            '/usr/bin/python',               // Older Python installations
            '/opt/python/bin/python3',       // Some hosting providers
            'python3',                       // System PATH
            'python',                        // Fallback
        ];
    }

    $python_path = null;
    foreach ($possible_python_paths as $path) {
        // Check if it's a full path (Windows: C:\... or Unix: /...)
        $is_full_path = ($is_windows && preg_match('/^[A-Z]:\\\\/i', $path)) ||
        (!$is_windows && $path[0] == '/');

        if ($is_full_path && file_exists($path)) {
            $python_path = $path;
            break;
        }

        // Try to find in system PATH
        if ($is_windows) {
            $check = shell_exec("where " . escapeshellarg($path) . " 2>nul");
        } else {
            $check = shell_exec("which " . escapeshellarg($path) . " 2>/dev/null");
        }

        if (!empty($check)) {
            $python_path = trim(explode("\n", $check)[0]); // Get first line on Windows
            break;
        }
    }

    // If no Python found, try to get it from shell
    if (!$python_path) {
        if ($is_windows) {
            $python_path = trim(shell_exec("where python 2>nul"));
            if (!empty($python_path)) {
                $python_path = trim(explode("\n", $python_path)[0]);
            }
        } else {
            $python_path = trim(shell_exec("which python3 2>/dev/null || which python 2>/dev/null"));
        }
    }

    // Final fallback
    if (!$python_path) {
        $python_path = $is_windows ? 'python' : 'python3';
    }

    // Build the command - use temp file approach on Windows for reliability

    // Build command differently based on OS
    if ($is_windows) {
        // On Windows, use temporary JSON file to avoid command-line escaping issues
        $temp_json_file = sys_get_temp_dir() . DIRECTORY_SEPARATOR . 'pdf_texts_' . uniqid() . '.json';
        file_put_contents($temp_json_file, json_encode($texts_to_remove));

        $cmd = '"' . $python_path . '" ' .
            '"' . $script_path . '" ' .
            '"' . $pdf_file_tmp . '" ' .
            '"' . $output_file . '" ' .
            '--json-file "' . $temp_json_file . '" --debug';
    } else {
        $json_texts = json_encode($texts_to_remove);
        $cmd = escapeshellarg($python_path) . " " .
        escapeshellarg($script_path) . " " .
        escapeshellarg($pdf_file_tmp) . " " .
        escapeshellarg($output_file) . " " .
            "--json " . escapeshellarg($json_texts) . " --debug";
    }

    echo $cmd;

    // Execute the Python script
    exec($cmd . ' 2>&1', $output, $return_code);

    // Clean up temp file if on Windows
    if ($is_windows && isset($temp_json_file) && file_exists($temp_json_file)) {
        @unlink($temp_json_file);
    }

    // Parse JSON output from Python script
    $json_output = implode("\n", $output);
    $result = json_decode($json_output, true);

    // Add debug info about Python path
    $debug_python_info = [
        'python_path' => $python_path,
        'python_exists' => file_exists($python_path) ? 'yes' : 'no',
        'python_executable' => is_executable($python_path) ? 'yes' : 'no',
        'command' => $cmd
    ];

    if ($return_code == 0 && $result && $result['success']) {
        // echo "<div class='container-fluid'>";
        echo "<div class='alert alert-success'>";
        echo "<h4><i class='fa fa-check-circle'></i> PDF Processed Successfully!</h4>";
        // echo "<p>" . htmlspecialchars($result['message']) . "</p>";
        // echo "<p><small>Processing details:</small></p>";
        // echo "<ul>";
        // echo "<li>Pages processed: " . $result['pages_processed'] . "</li>";
        // echo "<li>Total occurrences found: " . $result['occurrences_found'] . "</li>";
        // echo "<li>Total occurrences removed: " . $result['occurrences_removed'] . "</li>";
        // echo "</ul>";
        echo "</div>";

        // Show breakdown per text string
        // if (!empty($result['text_breakdown'])) {
        //     echo "<div class='alert alert-info'>";
        //     echo "<h5>Breakdown by Text String:</h5>";
        //     echo "<table class='table table-striped table-sm'>";
        //     echo "<thead><tr><th>Text</th><th>Found</th><th>Removed</th></tr></thead>";
        //     echo "<tbody>";
        //     foreach ($result['text_breakdown'] as $text => $stats) {
        //         echo "<tr>";
        //         echo "<td>" . htmlspecialchars($text) . "</td>";
        //         echo "<td><span class='badge badge-info'>" . $stats['found'] . "</span></td>";
        //         echo "<td><span class='badge badge-success'>" . $stats['removed'] . "</span></td>";
        //         echo "</tr>";
        //     }
        //     echo "</tbody>";
        //     echo "</table>";
        //     echo "</div>";
        // }

        // DEBUG INFO
        // if (!empty($result['debug_info'])) {
        //     echo "<div class='alert alert-warning'>";
        //     echo "<h5>Debug Information:</h5>";

        //     if (isset($result['debug_info']['page_0_text'])) {
        //         echo "<details><summary>First page text sample (click to expand)</summary><pre>";
        //         echo htmlspecialchars($result['debug_info']['page_0_text']);
        //         echo "</pre></details>";
        //     }

        //     if (isset($result['debug_info']['text_instances']) && !empty($result['debug_info']['text_instances'])) {
        //         echo "<details><summary>Text instances removed (click to expand)</summary><pre>";
        //         echo json_encode($result['debug_info']['text_instances'], JSON_PRETTY_PRINT);
        //         echo "</pre></details>";
        //     }

        //     echo "</div>";
        // }

        return $output_file;
    }

    return false;

}

function getPythonPath()
{

    // Detect OS
    $is_windows = (strtoupper(substr(PHP_OS, 0, 3)) === 'WIN');

    // Try to find Python in common locations
    $possible_python_paths = [];

    if ($is_windows) {
        // Windows paths
        $possible_python_paths = [
            'C:\\Users\\Lenovo\\AppData\\Local\\Programs\\Python\\Python314\\python.exe',
            'C:\\Users\\Lenovo\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe',
            'C:\\Python314\\python.exe',
            'C:\\Python313\\python.exe',
            'C:\\Python312\\python.exe',
            'C:\\Python311\\python.exe',
            'C:\\Python310\\python.exe',
            'python',  // Try from PATH
        ];
    } else {
        // Unix/Linux/Mac paths
        $possible_python_paths = [
            __DIR__ . '/venv/bin/python3',  // Local virtual environment
            '/usr/bin/python3',              // Common Linux location
            '/usr/local/bin/python3',        // Alternative Linux location
            '/usr/bin/python',               // Older Python installations
            '/opt/python/bin/python3',       // Some hosting providers
            'python3',                       // System PATH
            'python',                        // Fallback
        ];
    }

    $python_path = null;
    foreach ($possible_python_paths as $path) {
        // Check if it's a full path (Windows: C:\... or Unix: /...)
        $is_full_path = ($is_windows && preg_match('/^[A-Z]:\\\\/i', $path)) ||
        (!$is_windows && $path[0] == '/');

        if ($is_full_path && file_exists($path)) {
            $python_path = $path;
            break;
        }

        // Try to find in system PATH
        if ($is_windows) {
            $check = shell_exec("where " . escapeshellarg($path) . " 2>nul");
        } else {
            $check = shell_exec("which " . escapeshellarg($path) . " 2>/dev/null");
        }

        if (!empty($check)) {
            $python_path = trim(explode("\n", $check)[0]); // Get first line on Windows
            break;
        }
    }

    // If no Python found, try to get it from shell
    if (!$python_path) {
        if ($is_windows) {
            $python_path = trim(shell_exec("where python 2>nul"));
            if (!empty($python_path)) {
                $python_path = trim(explode("\n", $python_path)[0]);
            }
        } else {
            $python_path = trim(shell_exec("which python3 2>/dev/null || which python 2>/dev/null"));
        }
    }

    // Final fallback
    if (!$python_path) {
        $python_path = $is_windows ? 'python' : 'python3';
    }

    return $python_path;
}