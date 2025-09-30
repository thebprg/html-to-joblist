from bs4 import BeautifulSoup
from typing import Dict, List, Any
import re


class HTMLParser:
    """A comprehensive HTML parser that extracts various types of content from HTML."""
    
    def __init__(self):
        self.soup = None
    
    def parse_html(self, html_content: str) -> Dict[str, Any]:
        """
        Parse HTML content and extract various elements.
        
        Args:
            html_content (str): The HTML content to parse
            
        Returns:
            Dict[str, Any]: Dictionary containing parsed content
        """
        try:
            self.soup = BeautifulSoup(html_content, 'html.parser')
            
            result = {
                'title': self._extract_title(),
                'job_postings': self._extract_job_postings_minimal(),  # Use unified extraction
                'headings': self._extract_headings(),
                'paragraphs': self._extract_paragraphs(),
                'links': self._extract_links(),
                'images': self._extract_images(),
                'lists': self._extract_lists(),
                'tables': self._extract_tables(),
                'forms': self._extract_forms(),
                'meta_tags': self._extract_meta_tags(),
                'text_content': self._extract_text_content()
            }
            
            return result
            
        except Exception as e:
            return {'error': f'Error parsing HTML: {str(e)}'}
    
    def _extract_title(self) -> str:
        """Extract the page title."""
        title_tag = self.soup.find('title')
        return title_tag.get_text().strip() if title_tag else 'No title found'
    
    def _extract_job_postings(self) -> List[Dict[str, Any]]:
        """Extract job postings from career listings container."""
        job_postings = []
        
        # Remove non-visible elements first
        for element in self.soup.find_all(['script', 'style', 'meta', 'link', 'title', 'noscript']):
            element.decompose()
        
        # Remove hidden elements
        for element in self.soup.find_all(attrs={'style': lambda x: x and 'display: none' in x.lower()}):
            element.decompose()
        
        for element in self.soup.find_all(attrs={'style': lambda x: x and 'visibility: hidden' in x.lower()}):
            element.decompose()
        
        # First, try to find the main container with all job listings
        # Look for common patterns in job listing containers
        main_containers = self.soup.find_all(attrs={
            'class': lambda x: x and any(word in str(x).lower() for word in [
                'job', 'career', 'listing', 'posting', 'opportunity', 'position', 'vacancy'
            ])
        })
        
        if not main_containers:
            # If no main container found, look for repeated div structures
            main_containers = [self.soup]
        
        # Process each main container
        posting_index = 0
        processed_elements = set()  # Track processed elements to avoid duplicates
        
        for main_container in main_containers:
            # First, prioritize individual job links (<a> tags)
            job_links = main_container.find_all('a', href=lambda x: x and '/job' in x.lower())
            
            for link in job_links:
                if self._is_job_posting_container(link) and link not in processed_elements:
                    # Add this element and all its descendants to processed set
                    processed_elements.add(link)
                    for descendant in link.descendants:
                        if hasattr(descendant, 'name'):  # Only add Tag objects
                            processed_elements.add(descendant)
                    
                    posting_index += 1
                    job_data = self._extract_job_posting_data(link, posting_index)
                    if job_data:
                        job_postings.append(job_data)
            
            # Then, look for other job containers (div, article, li, section) but exclude ones that already contain processed links
            other_candidates = main_container.find_all(['div', 'article', 'li', 'section'], recursive=True)
            
            for candidate in other_candidates:
                # Skip if this candidate contains any processed links (to avoid duplicate parent containers)
                contains_processed_link = False
                for processed in processed_elements:
                    if processed.name == 'a' and processed in candidate.find_all('a'):
                        contains_processed_link = True
                        break
                
                if not contains_processed_link and self._is_job_posting_container(candidate) and candidate not in processed_elements:
                    # Add this element and all its descendants to processed set
                    processed_elements.add(candidate)
                    for descendant in candidate.descendants:
                        if hasattr(descendant, 'name'):  # Only add Tag objects
                            processed_elements.add(descendant)
                    
                    posting_index += 1
                    job_data = self._extract_job_posting_data(candidate, posting_index)
                    if job_data:
                        job_postings.append(job_data)
        
        return job_postings
    
    def _is_job_posting_container(self, element) -> bool:
        """Check if an element looks like a job posting container - very relaxed criteria."""
        text = element.get_text().strip()
        text_lower = text.lower()
        
        if len(text) < 10:  # Too short - reduced threshold
            return False
        
        # Check for job-related keywords
        job_keywords = [
            'apply', 'job', 'position', 'role', 'career', 'hiring', 'employment',
            'salary', 'experience', 'qualification', 'requirement', 'posted',
            'full-time', 'part-time', 'remote', 'location', 'department', 'engineer',
            'manager', 'analyst', 'developer', 'designer', 'consultant', 'intern',
            'opportunity', 'vacancy', 'opening', 'title:', 'company:', 'location:',
            'software', 'data', 'sales', 'marketing', 'hr', 'finance', 'operations'
        ]
        
        # Get element attributes
        element_class = element.get('class', [])
        element_id = element.get('id', '')
        
        # Check if this element is likely a job posting
        has_job_class = any(keyword in str(element_class).lower() for keyword in job_keywords)
        has_job_id = any(keyword in str(element_id).lower() for keyword in job_keywords)
        has_job_text = any(keyword in text_lower for keyword in job_keywords)
        
        # Check if element contains link (most job postings have links)
        has_link = bool(element.find('a', href=True))
        
        # Check if element itself is a link with job-like href
        is_job_link = (
            element.name == 'a' and 
            element.get('href') and 
            '/job' in element.get('href', '').capitalize()
        )
        
        # Much more relaxed criteria - prioritize finding job postings
        return (
            (has_job_class or has_job_id or has_job_text or has_link or is_job_link) and
            len(element.find_all(['div', 'span'], recursive=False)) < 20  # Reasonable nesting level
        )
    
    def _extract_job_posting_data(self, container, index: int) -> Dict[str, Any]:
        """Extract job data in strict hierarchical order - handles nested link structures."""
        
        
        job_data = {
            'index': index,
            'title': '',
            'link': '',
            'details': []
        }
        
        # Check if the container itself is a link (like Meta/Facebook job format)
        if container.name == 'a' and container.get('href'):
            job_data['link'] = container.get('href', '')
            
            # Extract title from first meaningful element only
            # Look for common title selectors first
            title_elem = container.find(['span', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'], 
                                      class_=lambda x: x and any(word in str(x).lower() 
                                      for word in ['title', 'job-title', 'tile-title']))
            
            if title_elem:
                job_data['title'] = title_elem.get_text().strip()
            else:
                # Fallback: get first direct text child or first element with substantial text
                direct_text = container.find(string=True, recursive=False)
                if direct_text and len(direct_text.strip()) > 3:
                    job_data['title'] = direct_text.strip()
                else:
                    # Get first element with text
                    first_elem = container.find(['span', 'div', 'p'])
                    if first_elem:
                        job_data['title'] = first_elem.get_text().strip()[:100]  # Limit title length
            
            # Extract remaining details separately - only from leaf elements to avoid duplicates
            elements = container.find_all(['div', 'span'], recursive=True)
            details_texts = []
            
            for elem in elements:
                # Check if this element has text-containing children
                text_children = elem.find_all(['div', 'span'], recursive=True)
                text_descendants = [child for child in text_children if child.get_text().strip()]
                
                # Only extract text from leaf elements (no text-containing descendants)
                if not text_descendants:
                    text = elem.get_text().strip()
                    # Filter out empty strings, whitespace-only strings, and very short strings
                    if (text and len(text.strip()) > 2 and not text.isspace() and 
                        text != job_data['title']):  # Exclude the title
                        details_texts.append(text)
            
            # Remove duplicates while preserving order
            unique_details = []
            for text in details_texts:
                if text not in unique_details:
                    unique_details.append(text)
            
            job_data['details'].extend(unique_details)
        
        # Check if there's a nested link (link inside divs) OR parent link
        else:
            # First, try to find links within the container
            all_links = container.find_all('a', href=True)
            
            # If no links in container, check parent containers
            if not all_links:
                current = container.parent
                attempts = 0
                while current and attempts < 5:  # Search up to 5 levels up
                    parent_links = current.find_all('a', href=True)
                    if parent_links:
                        all_links = parent_links
                        break
                    current = current.parent
                    attempts += 1
            
            if all_links:
                job_data['link'] = all_links[0].get('href', '')
                
            # Extract title from first meaningful element only
            # Look for common title selectors first
            title_elem = container.find(['span', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'], 
                                      class_=lambda x: x and any(word in str(x).lower() 
                                      for word in ['title', 'job-title', 'tile-title']))
            
            if title_elem:
                job_data['title'] = title_elem.get_text().strip()
            else:
                # Fallback: get first direct text child or first element with substantial text
                direct_text = container.find(string=True, recursive=False)
                if direct_text and len(direct_text.strip()) > 3:
                    job_data['title'] = direct_text.strip()
                else:
                    # Get first element with text
                    first_elem = container.find(['span', 'div', 'p'])
                    if first_elem:
                        job_data['title'] = first_elem.get_text().strip()[:100]  # Limit title length
            
            # Extract remaining details separately - only from leaf elements to avoid duplicates
            elements = container.find_all(['div', 'span', 'p'], recursive=True)
            details_texts = []
            
            for elem in elements:
                # Check if this element has text-containing children
                text_children = elem.find_all(['div', 'span', 'p'], recursive=True)
                text_descendants = [child for child in text_children if child.get_text().strip()]
                
                # Only extract text from leaf elements (no text-containing descendants)
                if not text_descendants:
                    text = elem.get_text().strip()
                    # Filter out empty strings, whitespace-only strings, and very short strings
                    if (text and len(text.strip()) > 2 and not text.isspace() and 
                        text != job_data['title']):  # Exclude the title
                        details_texts.append(text)
            
            # Remove duplicates while preserving order
            unique_details = []
            for text in details_texts:
                if text not in unique_details:
                    unique_details.append(text)
            
            job_data['details'].extend(unique_details)
        
        return job_data

    def _extract_job_postings_minimal(self) -> List[Dict[str, str]]:
        """Extract only description and link for job postings within a container.

        This method handles both cases:
        1. Links inside the job div (attached to heading text or buttons)
        2. Links attached to the job container div itself
        
        It identifies candidate containers and extracts the best link and description.
        """

        if not self.soup:
            return []

        root = self.soup
        candidate_containers: List[Any] = []

        # Strategy: Find all potential job containers with a unified approach
        # First, try to find direct children of the root that look like job postings
        top_level_elements = [el for el in root.find_all(recursive=False) if getattr(el, 'name', None)]
        
        if len(top_level_elements) == 1 and top_level_elements[0].name in ['div', 'section', 'ul', 'ol']:
            # Single container with multiple job postings
            parent = top_level_elements[0]
            direct_children = [child for child in parent.find_all(recursive=False) if getattr(child, 'name', None)]
            
            # Check if parent itself looks like a job posting
            parent_has_job_content = self._has_job_like_content(parent)
            parent_has_link = (parent.find('a', href=True) or 
                              self._has_click_url(parent) or 
                              self._has_data_url(parent) or
                              (parent.name == 'a' and parent.get('href')))
            
            if len(direct_children) > 1:
                # Multiple children - check if they look like individual job postings
                job_like_children = []
                for child in direct_children:
                    child_has_job_content = self._has_job_like_content(child)
                    child_has_link = (child.find('a', href=True) or 
                                     self._has_click_url(child) or 
                                     self._has_data_url(child) or
                                     (child.name == 'a' and child.get('href')))
                    
                    if child_has_job_content or child_has_link:
                        job_like_children.append(child)
                
                if len(job_like_children) >= 2:
                    # Multiple children look like job postings - treat each as a job posting
                    candidate_containers = job_like_children
                elif parent_has_job_content and parent_has_link:
                    # Parent looks like a job posting - treat it as one
                    candidate_containers = [parent]
                elif len(job_like_children) == 1:
                    # Only one child looks like a job posting - use that child
                    candidate_containers = job_like_children
                else:
                    # No children look like job postings - treat parent as job if it has content/link
                    if parent_has_job_content or parent_has_link:
                        candidate_containers = [parent]
                    else:
                        # Fallback - treat each child as a job posting
                        candidate_containers = direct_children
            elif len(direct_children) == 1:
                # Single child - check if parent or child looks more like a job posting
                child = direct_children[0]
                child_has_job_content = self._has_job_like_content(child)
                child_has_link = (child.find('a', href=True) or 
                                 self._has_click_url(child) or 
                                 self._has_data_url(child) or
                                 (child.name == 'a' and child.get('href')))
                
                if (parent_has_job_content and parent_has_link) and not (child_has_job_content and child_has_link):
                    # Parent looks like a job posting, child doesn't
                    candidate_containers = [parent]
                else:
                    # Child looks like a job posting or both are ambiguous
                    candidate_containers = [child]
            else:
                # No children - parent is the job posting
                candidate_containers = [parent]
        else:
            # Multiple top-level elements or different structure - search broadly
            for el in root.find_all(['div', 'article', 'li', 'section', 'a'], recursive=True):
                if not getattr(el, 'name', None):
                    continue
                
                text_len = len(el.get_text(strip=True))
                if text_len < 15:  # Too short to be a job posting
                    continue
                
                # Check if this element has job-like characteristics
                has_job_content = self._has_job_like_content(el)
                has_link = (el.find('a', href=True) or 
                           self._has_click_url(el) or 
                           self._has_data_url(el) or
                           (el.name == 'a' and el.get('href')))
                
                # Include if it has job content OR has a link (more permissive)
                if has_job_content or has_link:
                    candidate_containers.append(el)

        # Remove nested duplicates (child containers that are already covered by parent)
        pruned_candidates: List[Any] = []
        for candidate in candidate_containers:
            is_nested = False
            for other in candidate_containers:
                if other is not candidate and candidate in other.find_all():
                    is_nested = True
                    break
            if not is_nested:
                pruned_candidates.append(candidate)

        # If we pruned too aggressively, use original list
        if len(pruned_candidates) < 1 and len(candidate_containers) > 0:
            pruned_candidates = candidate_containers

        results: List[Dict[str, str]] = []
        seen_snippets = set()

        for candidate in pruned_candidates:
            link = self._find_best_link_unified(candidate)
            description = self._build_description(candidate)

            # Skip empty descriptions
            if not description:
                continue

            # Deduplicate by description + link combination
            key = (description[:120] or '') + '|' + (link or '')
            if key in seen_snippets:
                continue
            seen_snippets.add(key)

            results.append({'description': description, 'link': link})

        return results

    def _has_click_url(self, element: Any) -> bool:
        """Detect if element or its children have an onclick with a URL redirect."""
        patt = re.compile(r"(?:location\.(?:href|replace)|window\.open|document\.location)\s*\(?'([^'\"]+)\"?'?\)", re.IGNORECASE)
        # Check current element
        onclick = element.get('onclick', '') or ''
        if patt.search(onclick):
            return True
        # Check descendants quickly
        for el in element.find_all(attrs={'onclick': True}):
            if patt.search(el.get('onclick', '')):
                return True
        return False

    def _has_data_url(self, element: Any) -> bool:
        """Detect presence of url-like data attributes."""
        candidate_attrs = ['data-url', 'data-href', 'data-link', 'data-target-url']
        # Check element itself
        if any(element.get(attr) for attr in candidate_attrs):
            return True
        # Check descendants
        for attr in candidate_attrs:
            if element.find(attrs={attr: True}):
                return True
        return False

    def _extract_url_from_onclick(self, element: Any) -> str:
        """Extract URL from common onclick patterns, if any."""
        patt = re.compile(r"(?:location\.(?:href|replace)|window\.open|document\.location)\s*\(?['\"]([^'\"]+)['\"]\)?", re.IGNORECASE)
        onclick = element.get('onclick', '') or ''
        match = patt.search(onclick)
        if match:
            return match.group(1)
        for el in element.find_all(attrs={'onclick': True}):
            match = patt.search(el.get('onclick', ''))
            if match:
                return match.group(1)
        return ''

    def _has_job_like_content(self, element: Any) -> bool:
        """Check if element contains job-like content."""
        text = element.get_text().strip().lower()
        if len(text) < 10:  # Require more substantial content
            return False
        
        # Check for job-related keywords (more specific)
        job_keywords = [
            'job', 'position', 'role', 'career', 'hiring', 'employment',
            'salary', 'experience', 'qualification', 'requirement', 'posted',
            'full-time', 'part-time', 'remote', 'location', 'department', 'engineer',
            'manager', 'analyst', 'developer', 'consultant', 'intern',
            'opportunity', 'vacancy', 'opening', 'company', 'apply'
        ]
        
        # Check for job titles (more specific patterns)
        job_title_patterns = [
            'senior', 'junior', 'lead', 'principal', 'staff', 'director',
            'coordinator', 'specialist', 'associate', 'executive'
        ]
        
        has_job_keywords = any(keyword in text for keyword in job_keywords)
        has_job_title = any(pattern in text for pattern in job_title_patterns)
        
        # Also check if it's a substantial description (not just a title or short phrase)
        is_substantial = len(text) > 20 and (' ' in text)
        
        return has_job_keywords or (has_job_title and is_substantial)

    def _find_best_link_unified(self, container: Any) -> str:
        """Find the most likely link to the job details/application.
        
        Handles both cases:
        1. Container itself is a link (e.g., <a> tag wrapping job content)
        2. Links inside the container (anchors, buttons, data attributes)
        """
        
        # Case 1: Container itself is a link
        if container.name == 'a' and container.get('href'):
            href = container.get('href', '').strip()
            if href and (href.startswith('http') or href.startswith('/')):
                return href
        
        # Case 2: Look for links inside the container
        # Priority 1: Anchors with meaningful text or job-like hrefs
        anchors = container.find_all('a', href=True)
        scored: List[tuple[int, str]] = []
        for a in anchors:
            href = a.get('href', '').strip()
            text = (a.get_text() or '').strip().lower()
            score = 0
            if any(word in text for word in ['apply', 'view job', 'details', 'learn more']):
                score += 5
            if self._is_job_link(href):
                score += 4
            if href.startswith('http'):
                score += 2
            if len(text) > 12:
                score += 1
            if score > 0:
                scored.append((score, href))

        if scored:
            scored.sort(key=lambda x: (-x[0], len(x[1])))
            return scored[0][1]

        # Priority 2: data-* attributes with URLs
        for attr in ['data-url', 'data-href', 'data-link', 'data-target-url']:
            # Check container itself first
            if container.get(attr, '').strip():
                return container.get(attr).strip()
            # Then check descendants
            el = container.find(attrs={attr: True})
            if el and el.get(attr, '').strip():
                return el.get(attr).strip()

        # Priority 3: onclick location redirects
        url = self._extract_url_from_onclick(container)
        if url:
            return url

        # Priority 4: any reasonable absolute or root-relative link
        for a in anchors:
            href = a.get('href', '').strip()
            if href.startswith('http') or href.startswith('/'):
                return href

        return ''

    def _find_best_link(self, container: Any) -> str:
        """Legacy method - redirects to unified version."""
        return self._find_best_link_unified(container)

    def _build_description(self, container: Any) -> str:
        """Build a concise description from the container's text.

        - Collapses whitespace
        - Removes common UI words (Apply, Click, etc.)
        - Truncates to a reasonable length while keeping readability
        """
        # Clone text, excluding script/style
        for script in container.find_all(['script', 'style', 'noscript']):
            script.decompose()

        text = container.get_text(separator=' ', strip=True)
        if not text:
            return ''

        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove common CTA words and boilerplate fragments
        cta_words = [
            'apply now', 'apply', 'click here', 'learn more', 'read more', 'view job',
            'see details', 'submit', 'button', 'more', 'job id', 'reference', 'posted'
        ]
        lowered = text.lower()
        for word in cta_words:
            lowered = lowered.replace(word, ' ')
        text = re.sub(r'\s+', ' ', lowered).strip()

        # Make a concise snippet, but long enough to be useful
        if len(text) > 800:
            text = text[:800].rstrip() + '...'

        return text
    
    def _extract_job_title(self, container) -> str:
        """Extract job title with priority-based approach - more aggressive."""
        # Priority 1: Specific heading selectors
        title_selectors = [
            'h1[data-test*="title"]', 'h2[data-test*="title"]', 'h3[data-test*="title"]',
            '.job-title', '.position-title', '.title', '[data-test*="job-title"]',
            'h1', 'h2', 'h3'
        ]
        
        for selector in title_selectors:
            elem = container.select_one(selector)
            if elem:
                title = elem.get_text().strip()
                # Clean title - remove unwanted prefixes/suffixes
                title = self._clean_title(title)
                if title and len(title) < 150:  # Reasonable title length
                    return title
        
        # Priority 2: Links that look like job titles (more permissive)
        links = container.find_all('a', href=True)
        for link in links:
            href = link.get('href', '')
            link_text = link.get_text().strip()
            # Check if it's a job application link OR substantial text
            if (self._is_job_link(href) or len(link_text) > 15) and len(link_text) < 100:
                title = self._clean_title(link_text)
                if title and not any(word in title.lower() for word in ['apply', 'click', 'button', 'more']):
                    return title
        
        # Priority 3: Bold/strong elements (more permissive)
        for selector in ['strong', 'b', '[class*="bold"]', '[class*="heading"]']:
            elem = container.select_one(selector)
            if elem:
                title = self._clean_title(elem.get_text().strip())
                if title and len(title) > 5 and len(title) < 150:
                    return title
        
        # Priority 4: First substantial line of text (fallback)
        text_lines = [line.strip() for line in container.get_text().split('\n') if line.strip()]
        for line in text_lines[:5]:  # Check first 5 lines
            cleaned_line = self._clean_title(line)
            # Good title criteria: reasonable length, not too many words, starts with capital
            if (len(cleaned_line) > 10 and len(cleaned_line) < 100 and
                cleaned_line[0].isupper() and cleaned_line.count(' ') < 10 and
                not any(word in cleaned_line.lower() for word in ['posted', 'ago', 'apply', 'click'])):
                return cleaned_line
        
        return ''
    
    def _extract_company_name(self, container) -> str:
        """Extract company name."""
        # Method 1: Specific company selectors
        company_selectors = [
            '[data-test*="company"]', '.company-name', '.employer-name', 
            '.company', '[class*="company"]', '[class*="employer"]'
        ]
        
        for selector in company_selectors:
            elem = container.select_one(selector)
            if elem:
                company = elem.get_text().strip()
                if company and len(company) < 80:
                    return company
        
        # Method 2: Look in meta tags
        for meta in container.find_all('meta'):
            if meta.get('name', '').lower() in ['company', 'employer']:
                company = meta.get('content', '').strip()
                if company:
                    return company
        
        # Method 3: Smart text analysis
        text_lines = [line.strip() for line in container.get_text().split('\n') if line.strip()]
        
        for line in text_lines[:15]:  # Check first 15 lines only
            line_lower = line.lower()
            # Skip lines that contain job-related words (likely not company)
            if any(word in line_lower for word in ['job', 'position', 'role', 'engineer', 'manager', 'developer', 'analyst']):
                continue
            
            # Company names are usually: short, title case, not dates/numbers
            if (len(line) > 3 and len(line) < 60 and 
                line[0].isupper() and not any(char.isdigit() for char in line) and
                not any(word in line_lower for word in ['posted', 'ago', 'day', 'week', 'month'])):
                return line
        
        return ''
    
    def _extract_location(self, container) -> str:
        """Extract job location."""
        # Method 1: Location-specific selectors
        location_selectors = [
            '[data-test*="location"]', '.location', '.job-location', 
            '[class*="location"]', '.address', '.city'
        ]
        
        for selector in location_selectors:
            elem = container.select_one(selector)
            if elem:
                location = elem.get_text().strip()
                if location and len(location) < 100:
                    return self._clean_location(location)
        
        # Method 2: Text pattern matching
        text_lines = [line.strip() for line in container.get_text().split('\n') if line.strip()]
        
        for line in text_lines:
            line_lower = line.lower()
            
            # Skip if line is too long (likely description)
            if len(line) > 100:
                continue
                
            # Look for location indicators
            if any(word in line_lower for word in ['location', 'city', 'state', 'country', 'remote', 'hybrid', 'office']):
                location = self._extract_location_from_line(line)
                if location:
                    return location
            
            # Common city, state pattern
            if ', ' in line and len(line) < 50 and line.count(',') < 3:
                # Extract what looks like city, state
                location = self._clean_location(line)
                if location and self._looks_like_location(location):
                    return location
        
        return ''
    
    def _extract_salary(self, container) -> str:
        """Extract salary information."""
        text = container.get_text()
        
        # Pattern 1: Dollar amounts with ranges
        salary_patterns = [
            r'\$[\d,\s]+(?:\s*-\s*\$?[\d,\s]+)?(?:\s*[KMBKM]|\s*(?:thousand|million|billion))?',
            r'(?:USD|usd|\$)\s*[\d,\s]+(?:\s*-\s*[\d,\s]+)?(?:\s*[KMBKM])?',
        ]
        
        for pattern in salary_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                return matches[0].strip()
        
        # Pattern 2: Salary keywords
        text_lines = [line.strip() for line in text.split('\n') if line.strip()]
        for line in text_lines:
            line_lower = line.lower()
            if any(word in line_lower for word in ['salary', 'compensation', 'pay', 'rate', 'wage']) and '$' in line:
                return line
        
        return ''
    
    def _extract_posted_date(self, container) -> str:
        """Extract posted date."""
        text = container.get_text()
        
        # Pattern 1: Posted [date] patterns
        posted_patterns = [
            r'(?:Posted|Posted on|Posted\s+)([^\n]+?(?:ago|day|week|month|year|\d+))',
            r'\b(?:updated|modified)\s+([^\n]+)',
            r'(\d+\s*(?:day|week|month)s?\s+ago)',
            r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?:ruaryruary|ch|il|ay|ne|l|ust|tember|ober|ember)?\s+\d{1,2},?\s+\d{4}',
            r'\d{1,2}/\d{1,2}/\d{4}',
            r'\d{4}-\d{2}-\d{2}'
        ]
        
        for pattern in posted_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                date_str = matches[0] if isinstance(matches[0], str) else matches[0]
                if len(date_str.strip()) < 50:  # Reasonable date length
                    return date_str.strip()
        
        return ''
    
    def _extract_job_id(self, container) -> str:
        """Extract job ID."""
        text = container.get_text()
        
        # Common job ID patterns
        job_id_patterns = [
            r'Job ID[:\s]+(\d+)',
            r'ID[:\s]+(\d+)',
            r'Job\s+(\d+)',
            r'Ref[:\s]+(\d+)',
            r'Reference[:\s]+(\d+)',
            r'JOB?\s*#?\s*(\d+)',
        ]
        
        for pattern in job_id_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                return matches[0]
        
        # Extract from URLs
        links = container.find_all('a', href=True)
        for link in links:
            href = link.get('href', '')
            # Look for numeric patterns in URLs
            job_numbers = re.findall(r'/(\d+)', href)
            if job_numbers and len(job_numbers[-1]) >= 5:  # Likely job ID if >= 5 digits
                return job_numbers[-1]
        
        return ''
    
    def _extract_job_link(self, container) -> str:
        """Extract job application link."""
        links = container.find_all('a', href=True)
        
        # Priority 1: Apply links
        for link in links:
            href = link.get('href', '')
            link_text = link.get_text().strip().lower()
            
            if ('apply' in link_text or 'view job' in link_text or 'learn more' in link_text):
                return href
        
        # Priority 2: Job listing links
        for link in links:
            href = link.get('href', '')
            if self._is_job_link(href):
                return href
        
        # Priority 3: Any reasonable link
        for link in links:
            href = link.get('href', '')
            if href.startswith('/') or href.startswith('http'):
                return href
        
        return ''
    
    def _extract_description_and_requirements(self, container) -> Dict[str, str]:
        """Extract limited description and requirements."""
        text_lines = [line.strip() for line in container.get_text().split('\n') if line.strip()]
        
        description = ''
        requirements = ''
        
        # Smart section detection
        capturing_description = False
        capturing_requirements = False
        
        for i, line in enumerate(text_lines):
            line_lower = line.lower()
            
            # Stop if we've captured enough content for readability
            if len(description) > 200:
                capturing_description = False
            if len(requirements) > 300:
                capturing_requirements = False
            
            # Section headers
            if any(keyword in line_lower for keyword in ['requirements:', 'qualifications:', 'key skills:', 'must have:']):
                capturing_requirements = True
                capturing_description = False
                continue
            
            if any(keyword in line_lower for keyword in ['description:', 'about this role:', 'responsibilities:', 'what you\'ll do:']):
                capturing_description = True
                capturing_requirements = False
                continue
            
            # Stop capturing on certain keywords
            if any(keyword in line_lower for keyword in ['apply now', 'posted', 'salary', 'benefits', 'contact']):
                capturing_description = False
                capturing_requirements = False
            
            # Add content based on current section
            if capturing_description and len(line) > 20:
                description += line + ' '
            elif capturing_requirements and len(line) > 10:
                requirements += line + ' '
        
        return {
            'description': description.strip(),
            'requirements': requirements.strip()
        }
    
    # Helper methods
    def _clean_title(self, title: str) -> str:
        """Clean job title from unwanted prefixes/suffixes."""
        if not title:
            return ''
        
        # Remove common prefixes
        prefixes_to_remove = ['title:', 'position:', 'job:', 'role:']
        title_lower = title.lower()
        
        for prefix in prefixes_to_remove:
            if title_lower.startswith(prefix):
                title = title[len(prefix):].strip()
                break
        
        # Remove trailing ellipsis or read more
        title = re.sub(r'\s*\.{3,}\s*$', '', title)
        title = re.sub(r'\s*\.\.\.\s*$', '', title)
        
        return title.strip()
    
    def _clean_location(self, location: str) -> str:
        """Clean location text."""
        if not location:
            return ''
        
        # Remove prefixes
        prefixes_to_remove = ['location:', 'address:', 'city:', 'office:']
        location_lower = location.lower()
        
        for prefix in prefixes_to_remove:
            if location_lower.startswith(prefix):
                location = location[len(prefix):].strip()
                break
        
        return location.strip()
    
    def _looks_like_location(self, text: str) -> bool:
        """Check if text looks like a location."""
        # Simple heuristics: contains comma, uppercase words, not too long
        return (',' in text and len(text) < 80 and 
                any(char.isupper() for char in text) and
                not any(word in text.lower() for word in ['years', 'experience', 'skills', 'required']))
    
    def _extract_location_from_line(self, line: str) -> str:
        """Extract location from a line containing location keywords."""
        if 'location:' in line.lower():
            parts = line.split(':', 1)
            if len(parts) > 1:
                return parts[1].strip()
        return line
    
    def _is_job_link(self, href: str) -> bool:
        """Check if a URL looks like a job posting link."""
        href_lower = href.lower()
        job_indicators = ['/job', '/career', '/position', '/role', '/apply', '/vacancy']
        return any(indicator in href_lower for indicator in job_indicators)
    
    def _extract_headings(self) -> List[Dict[str, str]]:
        """Extract all headings (h1-h6) with their levels and text."""
        headings = []
        for i in range(1, 7):
            for heading in self.soup.find_all(f'h{i}'):
                headings.append({
                    'level': i,
                    'text': heading.get_text().strip(),
                    'tag': f'h{i}'
                })
        return headings
    
    def _extract_paragraphs(self) -> List[str]:
        """Extract all paragraph text."""
        paragraphs = []
        for p in self.soup.find_all('p'):
            text = p.get_text().strip()
            if text:
                paragraphs.append(text)
        return paragraphs
    
    def _extract_links(self) -> List[Dict[str, str]]:
        """Extract all links with their URLs and text."""
        links = []
        for a in self.soup.find_all('a', href=True):
            text = a.get_text().strip()
            href = a['href']
            if text or href:
                links.append({
                    'text': text or href,
                    'url': href
                })
        return links
    
    def _extract_images(self) -> List[Dict[str, str]]:
        """Extract all images with their alt text and sources."""
        images = []
        for img in self.soup.find_all('img'):
            src = img.get('src', '')
            alt = img.get('alt', '')
            if src:
                images.append({
                    'src': src,
                    'alt': alt
                })
        return images
    
    def _extract_lists(self) -> Dict[str, List[List[str]]]:
        """Extract ordered and unordered lists."""
        lists = {'ordered': [], 'unordered': []}
        
        # Extract ordered lists
        for ol in self.soup.find_all('ol'):
            items = [li.get_text().strip() for li in ol.find_all('li') if li.get_text().strip()]
            if items:
                lists['ordered'].append(items)
        
        # Extract unordered lists
        for ul in self.soup.find_all('ul'):
            items = [li.get_text().strip() for li in ul.find_all('li') if li.get_text().strip()]
            if items:
                lists['unordered'].append(items)
        
        return lists
    
    def _extract_tables(self) -> List[Dict[str, Any]]:
        """Extract table data."""
        tables = []
        for table in self.soup.find_all('table'):
            table_data = {
                'headers': [],
                'rows': []
            }
            
            # Extract headers
            for th in table.find_all('th'):
                header = th.get_text().strip()
                if header:
                    table_data['headers'].append(header)
            
            # Extract rows
            for tr in table.find_all('tr'):
                cells = [td.get_text().strip() for td in tr.find_all(['td', 'th']) if td.get_text().strip()]
                if cells:
                    table_data['rows'].append(cells)
            
            if table_data['rows']:
                tables.append(table_data)
        
        return tables
    
    def _extract_forms(self) -> List[Dict[str, Any]]:
        """Extract form data."""
        forms = []
        for form in self.soup.find_all('form'):
            form_data = {
                'action': form.get('action', ''),
                'method': form.get('method', 'get'),
                'inputs': []
            }
            
            # Extract form inputs
            for inp in form.find_all(['input', 'textarea', 'select']):
                input_data = {
                    'type': inp.get('type', inp.name),
                    'name': inp.get('name', ''),
                    'value': inp.get('value', ''),
                    'placeholder': inp.get('placeholder', '')
                }
                
                if inp.name == 'textarea':
                    input_data['value'] = inp.get_text().strip()
                elif inp.name == 'select':
                    options = inp.find_all('option')
                    input_data['options'] = [
                        {'value': opt.get('value', ''), 'text': opt.get_text().strip()} 
                        for opt in options
                    ]
                
                form_data['inputs'].append(input_data)
            
            forms.append(form_data)  # Add even if no inputs
        
        return forms
    
    def _extract_meta_tags(self) -> List[Dict[str, str]]:
        """Extract meta tags."""
        meta_tags = []
        for meta in self.soup.find_all('meta'):
            name = meta.get('name', meta.get('property', ''))
            content = meta.get('content', '')
            if name and content:
                meta_tags.append({
                    'name': name,
                    'content': content
                })
        return meta_tags
    
    def _extract_text_content(self) -> str:
        """Extract all text content from the HTML, removing tags."""
        # Remove script and style elements
        for script in self.soup(["script", "style"]):
            script.decompose()
        
        # Get text
        text = self.soup.get_text()
        
        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = ' '.join(chunk for chunk in chunks if chunk)
        
        return text


def format_parsed_output(parsed_data: Dict[str, Any]) -> str:
    """
    Format the parsed data into a readable string.
    
    Args:
        parsed_data (Dict[str, Any]): The parsed HTML data
        
    Returns:
        str: Formatted output string
    """
    if 'error' in parsed_data:
        return f"Error: {parsed_data['error']}"
    
    output = []
    
    # Title
    if parsed_data.get('title'):
        output.append(f"📄 TITLE: {parsed_data['title']}")
    
    # Job Postings (unified extraction)
    if parsed_data.get('job_postings'):
        job_count = len(parsed_data['job_postings'])
        output.append(f"💼 JOB POSTINGS: {job_count} found")
        output.append("=" * 60)
        for i, job in enumerate(parsed_data['job_postings'], 1):
            output.append(f"🚀 JOB #{i}:")
            output.append("-" * 30)
            output.append(f"🔗 Link: {job.get('link') or 'NO LINK'}")
            snippet = (job.get('description') or '')
            if snippet:
                output.append("📝 Description:")
                output.append(f"  {snippet}")
        output.append("=" * 60)
    
    # Debug info if no job postings found
    elif not parsed_data.get('job_postings'):
        output.append("🚫 NO JOB POSTINGS FOUND")
        output.append("This could mean:")
        output.append("- Content doesn't contain job listings")
        output.append("- Job containers couldn't be detected")
        output.append("- Content structure is different than expected")
        output.append("=" * 60)
    
    # Clean up multiple consecutive spaces and empty lines
    formatted_text = "\n".join(output)
    
    # Remove multiple consecutive spaces (2+ spaces become 1 space)
    formatted_text = re.sub(r'[ ]{2,}', ' ', formatted_text)
    
    # Remove multiple consecutive newlines (2+ newlines become 1 newline)
    formatted_text = re.sub(r'\n\s*\n\s*\n+', '\n', formatted_text)
    
    return formatted_text