from flask import Flask, render_template, request, jsonify
from html_parser import HTMLParser, format_parsed_output
import os

app = Flask(__name__)

# Increase the maximum content length to handle large HTML files (100MB)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024

# Initialize the HTML parser
parser = HTMLParser()

@app.route('/')
def index():
    """Main page with the HTML input form."""
    return render_template('index.html')

@app.route('/parse', methods=['POST'])
def parse_html():
    """Parse the submitted HTML content."""
    try:
        # Get HTML content from form
        html_content = request.form.get('html_content', '').strip()
        
        # Log content size for debugging
        content_size = len(html_content.encode('utf-8'))
        
        if not html_content:
            return jsonify({
                'success': False,
                'error': 'Please provide HTML content to parse.'
            })
        
        # Check if content is too large before processing
        if content_size > 100 * 1024 * 1024:  # 100MB
            return jsonify({
                'success': False,
                'error': f'Content too large: {content_size / (1024*1024):.2f} MB. Maximum allowed is 100MB.'
            })
        
        # Parse the HTML
        try:
            parsed_data = parser.parse_html(html_content)
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Error during HTML parsing: {str(e)}'
            })
        
        if 'error' in parsed_data:
            return jsonify({
                'success': False,
                'error': parsed_data['error']
            })
        
        # Format the output
        try:
            formatted_output = format_parsed_output(parsed_data)
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Error during output formatting: {str(e)}'
            })
        
        return jsonify({
            'success': True,
            'formatted_output': formatted_output,
            'parsed_data': parsed_data
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'An error occurred while parsing: {str(e)}'
        })


@app.errorhandler(413)
def too_large(e):
    """Handle 413 Request Entity Too Large errors."""
    print(f"413 Error occurred: {e}")
    print(f"Request content length: {request.content_length}")
    print(f"Request content type: {request.content_type}")
    return jsonify({
        'success': False,
        'error': 'File too large. Please reduce the size of your HTML content (maximum 100MB).'
    }), 413

@app.errorhandler(Exception)
def handle_exception(e):
    """Handle all exceptions."""
    print(f"Exception occurred: {e}")
    print(f"Exception type: {type(e)}")
    if hasattr(request, 'content_length'):
        print(f"Request content length: {request.content_length}")
    if hasattr(request, 'content_type'):
        print(f"Request content type: {request.content_type}")
    return jsonify({
        'success': False,
        'error': f'An error occurred: {str(e)}'
    }), 500

@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({'status': 'healthy', 'message': 'HTML Parser is running'})



if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    app.run(debug=True, host='0.0.0.0', port=5002)
