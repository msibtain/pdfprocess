#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF Text Removal Script
Removes specified text from all pages of a PDF file

Works with Python 3.6+
Requires: PyMuPDF (fitz)
"""

import sys
import fitz  # PyMuPDF
import re
import json
from pathlib import Path


def remove_text_from_pdf(input_pdf, output_pdf, texts_to_remove, debug=False):
    """
    Remove specified text strings from a PDF file
    
    Args:
        input_pdf: Path to input PDF file
        output_pdf: Path to output PDF file
        texts_to_remove: List of text strings to remove
        debug: If True, return debug information
    
    Returns:
        dict: Result information including success status and statistics
    """
    result = {
        'success': False,
        'message': '',
        'occurrences_found': 0,
        'occurrences_removed': 0,
        'pages_processed': 0,
        'text_breakdown': {},
        'debug_info': {}
    }
    
    # Ensure texts_to_remove is a list
    if isinstance(texts_to_remove, str):
        texts_to_remove = [texts_to_remove]
    
    try:
        # Open the PDF
        doc = fitz.open(input_pdf)
        result['pages_processed'] = len(doc)
        
        all_text_instances = []
        
        # Initialize breakdown for each text string
        for text in texts_to_remove:
            result['text_breakdown'][text] = {'found': 0, 'removed': 0}
        
        # Process each page
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            if debug:
                # Get all text on the page for debugging
                page_text = page.get_text()
                if page_num == 0:  # Only first page for debug
                    result['debug_info']['page_0_text'] = page_text[:500]
            
            # Search for and remove each text string
            for text_to_remove in texts_to_remove:
                # Get all text instances with their positions
                text_instances = page.search_for(text_to_remove)
                count = len(text_instances)
                result['occurrences_found'] += count
                result['text_breakdown'][text_to_remove]['found'] += count
                
                # Remove each instance by covering it with a white rectangle
                for inst in text_instances:
                    # Get the rectangle area
                    rect = fitz.Rect(inst)
                    
                    # Add a redaction annotation to remove the text
                    annot = page.add_redact_annot(rect, fill=(1, 1, 1))
                    
                    all_text_instances.append({
                        'text': text_to_remove,
                        'page': page_num,
                        'rect': [rect.x0, rect.y0, rect.x1, rect.y1]
                    })
                
                result['text_breakdown'][text_to_remove]['removed'] = result['text_breakdown'][text_to_remove]['found']
            
            # Apply the redactions (this actually removes the text)
            page.apply_redactions()
            
            # Clean the page content stream
            try:
                page.clean_contents()
            except:
                pass
        
        result['occurrences_removed'] = result['occurrences_found']
        
        # Save the modified PDF
        doc.save(output_pdf, garbage=4, deflate=True, clean=True)
        doc.close()
        
        result['success'] = True
        
        # Create summary message
        total_removed = sum(info['removed'] for info in result['text_breakdown'].values())
        text_count = len(texts_to_remove)
        result['message'] = f'Successfully processed {result["pages_processed"]} pages and removed {total_removed} text instances ({text_count} different text strings)'
        
        if debug:
            result['debug_info']['text_instances'] = all_text_instances
        
    except Exception as e:
        result['success'] = False
        result['message'] = f'Error: {str(e)}'
        import traceback
        result['debug_info']['traceback'] = traceback.format_exc()
    
    return result


def main():
    """Main entry point for command line usage"""
    if len(sys.argv) < 4:
        print(json.dumps({
            'success': False,
            'message': 'Usage: python remove_text_from_pdf.py <input_pdf> <output_pdf> <text1> [text2] [text3] ... [--debug]\n' +
                      'Or: python remove_text_from_pdf.py <input_pdf> <output_pdf> --json \'["text1", "text2"]\' [--debug]\n' +
                      'Or: python remove_text_from_pdf.py <input_pdf> <output_pdf> --json-file <json_file_path> [--debug]'
        }))
        sys.exit(1)
    
    input_pdf = sys.argv[1]
    output_pdf = sys.argv[2]
    debug = '--debug' in sys.argv
    
    # Check if using JSON format
    texts_to_remove = []
    if len(sys.argv) > 3 and sys.argv[3] == '--json':
        # JSON format: --json '["text1", "text2"]'
        if len(sys.argv) < 5:
            print(json.dumps({
                'success': False,
                'message': 'JSON array required after --json flag'
            }))
            sys.exit(1)
        try:
            texts_to_remove = json.loads(sys.argv[4])
            if not isinstance(texts_to_remove, list):
                texts_to_remove = [texts_to_remove]
        except json.JSONDecodeError as e:
            print(json.dumps({
                'success': False,
                'message': f'Invalid JSON: {str(e)}'
            }))
            sys.exit(1)
    elif len(sys.argv) > 3 and sys.argv[3] == '--json-file':
        # JSON file format: --json-file path/to/file.json
        if len(sys.argv) < 5:
            print(json.dumps({
                'success': False,
                'message': 'JSON file path required after --json-file flag'
            }))
            sys.exit(1)
        try:
            json_file_path = sys.argv[4]
            with open(json_file_path, 'r', encoding='utf-8') as f:
                texts_to_remove = json.load(f)
            if not isinstance(texts_to_remove, list):
                texts_to_remove = [texts_to_remove]
        except FileNotFoundError:
            print(json.dumps({
                'success': False,
                'message': f'JSON file not found: {json_file_path}'
            }))
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(json.dumps({
                'success': False,
                'message': f'Invalid JSON in file: {str(e)}'
            }))
            sys.exit(1)
    else:
        # Multiple arguments format
        for i in range(3, len(sys.argv)):
            if sys.argv[i] not in ['--debug', '--json-file']:
                texts_to_remove.append(sys.argv[i])
    
    if not texts_to_remove:
        print(json.dumps({
            'success': False,
            'message': 'At least one text string to remove is required'
        }))
        sys.exit(1)
    
    # Check if input file exists
    if not Path(input_pdf).exists():
        print(json.dumps({
            'success': False,
            'message': f'Input file not found: {input_pdf}'
        }))
        sys.exit(1)
    
    # Process the PDF
    result = remove_text_from_pdf(input_pdf, output_pdf, texts_to_remove, debug)
    
    # Output result as JSON
    print(json.dumps(result, indent=2))
    
    # Exit with appropriate code
    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()

