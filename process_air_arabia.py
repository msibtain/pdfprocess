#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Air Arabia PDF Processing Script
Removes AGENT DETAILS and FARE RULES sections from Air Arabia reservation PDFs
"""

import fitz  # PyMuPDF
import sys
import json
from pathlib import Path


def find_section_bounds(page, section_title):
    """
    Find the start and end Y coordinates of a section by finding the next section that appears.
    
    Args:
        page: PDF page object
        section_title: Title of the section to find
    
    Returns:
        tuple: (start_y, end_y) or None if section not found
    """
    # Find the section title
    title_instances = page.search_for(section_title)
    
    if not title_instances:
        return None
    
    start_y = title_instances[0].y0
    
    # Get all major section headings to find which one comes next
    major_sections = [
        "TRAVEL SEGMENTS",
        "LOCAL CALL CENTER DETAILS",
        "E TICKET DETAILS",
        "ANCILLARY DETAILS",
        "FARE RULES"
    ]
    
    # Find all these sections
    section_positions = {}
    for section in major_sections:
        instances = page.search_for(section)
        if instances:
            section_positions[section] = instances[0].y0
    
    # Find the first section that comes after our target section
    end_y = page.rect.height  # Default to end of page
    
    for section, y_pos in sorted(section_positions.items(), key=lambda x: x[1]):
        if y_pos > start_y:
            end_y = y_pos - 5  # Slightly above the next section
            break
    
    return (start_y, end_y)


def remove_section(page, section_title):
    """
    Remove a specific section from a PDF page by finding its bounds and removing only that section.
    
    Args:
        page: PDF page object
        section_title: Title of the section to remove
    
    Returns:
        int: Number of redactions added
    """
    bounds = find_section_bounds(page, section_title)
    
    if bounds is None:
        return 0
    
    start_y, end_y = bounds
    
    # Get page dimensions
    page_rect = page.rect
    
    # Create a rectangle covering only this section
    remove_rect = fitz.Rect(
        0,  # left
        start_y - 5,  # top (slightly above the title)
        page_rect.width,  # right
        end_y  # bottom (end of this section)
    )
    
    # Add redaction for the entire section
    annot = page.add_redact_annot(remove_rect, fill=(1, 1, 1))
    
    return 1


def process_air_arabia_pdf(input_pdf, output_pdf, debug=False):
    """
    Process Air Arabia PDF by removing AGENT DETAILS and FARE RULES sections
    
    Args:
        input_pdf: Path to input PDF file
        output_pdf: Path to output PDF file
        debug: If True, return debug information
    
    Returns:
        dict: Result information including success status and statistics
    """
    result = {
        'success': False,
        'message': '',
        'pages_processed': 0,
        'sections_removed': []
    }
    
    try:
        # Open the PDF
        doc = fitz.open(input_pdf)
        result['pages_processed'] = len(doc)
        
        # Sections to remove
        sections_to_remove = ["PASSENGER CONTACT DETAILS", "LOCAL CALL CENTER DETAILS", "AGENT DETAILS", "FARE RULES"]
        
        removed_sections = []
        
        # Process each page
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            for section_title in sections_to_remove:
                count = remove_section(page, section_title)
                if count > 0:
                    removed_sections.append(f"Page {page_num + 1}: {section_title}")
            
            # Apply the redactions (this actually removes the text)
            page.apply_redactions()
            
            # Clean the page content stream
            try:
                page.clean_contents()
            except:
                pass
        
        result['sections_removed'] = removed_sections
        
        # Save the modified PDF
        doc.save(output_pdf, garbage=4, deflate=True, clean=True)
        doc.close()
        
        result['success'] = True
        result['message'] = f'Successfully processed {result["pages_processed"]} pages, removed {len(removed_sections)} sections'
        
    except Exception as e:
        result['success'] = False
        result['message'] = f'Error: {str(e)}'
        import traceback
        result['traceback'] = traceback.format_exc()
    
    return result


def main():
    """Main entry point for command line usage"""
    if len(sys.argv) < 3:
        print(json.dumps({
            'success': False,
            'message': 'Usage: python process_air_arabia.py <input_pdf> <output_pdf> [--debug]'
        }))
        sys.exit(1)
    
    input_pdf = sys.argv[1]
    output_pdf = sys.argv[2]
    debug = '--debug' in sys.argv
    
    # Check if input file exists
    if not Path(input_pdf).exists():
        print(json.dumps({
            'success': False,
            'message': f'Input file not found: {input_pdf}'
        }))
        sys.exit(1)
    
    # Process the PDF
    result = process_air_arabia_pdf(input_pdf, output_pdf, debug)
    
    # Output result as JSON
    print(json.dumps(result, indent=2))
    
    # Exit with appropriate code
    sys.exit(0 if result['success'] else 1)


if __name__ == '__main__':
    main()
