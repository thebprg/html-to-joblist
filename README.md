# HTML Parser Web Application

A Python-based HTML parser with a beautiful web interface that allows you to parse HTML content and extract structured information.

## Features

- **HTML Content Parsing**: Parse HTML content directly from text input
- **URL Parsing**: Parse HTML content from any website URL
- **Comprehensive Extraction**: Extract titles, headings, paragraphs, links, images, lists, tables, forms, and meta tags
- **Beautiful Web Interface**: Modern, responsive UI with tabs and real-time parsing
- **Copy to Clipboard**: Easy copying of parsed results
- **Error Handling**: Robust error handling with user-friendly messages

## Installation

1. **Clone or download the project files**

2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. **Start the application**:
   ```bash
   python app.py
   ```

2. **Open your web browser** and navigate to:
   ```
   http://localhost:5000
   ```

3. **Parse HTML content**:
   - **HTML Content Tab**: Paste your HTML content in the text area and click "Parse HTML"
   - **URL Tab**: Enter a website URL and click "Parse from URL"

4. **View results**: The parsed output will be displayed in the right panel with structured information including:
   - Page title
   - Headings (H1-H6)
   - Paragraphs
   - Links with URLs
   - Images with alt text
   - Lists (ordered and unordered)
   - Tables with headers and rows
   - Forms with input fields
   - Meta tags
   - Clean text content

## API Endpoints

- `GET /` - Main web interface
- `POST /parse` - Parse HTML content from form data
- `POST /parse_url` - Parse HTML content from a URL
- `GET /health` - Health check endpoint

## Project Structure

```
parser_C/
├── app.py                 # Flask web application
├── html_parser.py         # HTML parsing logic
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── templates/
│   └── index.html        # Web interface template
└── static/
    └── style.css         # CSS styling
```

## Dependencies

- **Flask**: Web framework
- **BeautifulSoup4**: HTML parsing library
- **requests**: HTTP library for URL fetching
- **lxml**: XML/HTML parser backend

## Example Usage

The application comes with a sample HTML page pre-loaded. You can:

1. Parse the sample content to see how it works
2. Try parsing a real website by entering a URL
3. Copy the results to use in other applications

## Error Handling

The application handles various error scenarios:
- Invalid HTML content
- Network errors when fetching URLs
- Malformed URLs
- Server errors

All errors are displayed in a user-friendly format in the web interface.

## Browser Compatibility

The web interface works on all modern browsers including:
- Chrome
- Firefox
- Safari
- Edge

## Contributing

Feel free to submit issues, feature requests, or pull requests to improve the application.

