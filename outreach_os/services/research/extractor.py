"""Heuristic extraction from website HTML."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlparse

from outreach_os.services.research.shopify_detector import detect_platform, detect_stack_tools


TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
META_DESCRIPTION_RE = re.compile(
    r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
    re.IGNORECASE | re.DOTALL,
)
PRICE_RE = re.compile(
    r"(?:₹|\$|€|£)\s?\d[\d,]*(?:\.\d{1,2})?|(?:rs\.?|inr)\s?\d[\d,]*(?:\.\d{1,2})?",
    re.IGNORECASE,
)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
FAQ_RE = re.compile(r"\bfaq\b|\bfrequently asked\b", re.IGNORECASE)
NEWSLETTER_RE = re.compile(r"newsletter|subscribe|get updates|join our list", re.IGNORECASE)
SHIPPING_RE = re.compile(r"free shipping|shipping policy|ships worldwide|delivery", re.IGNORECASE)
SUBSCRIPTION_RE = re.compile(r"subscribe and save|subscription|deliver every|monthly", re.IGNORECASE)
REVIEW_RE = re.compile(r"review|testimonial|rated|stars?", re.IGNORECASE)


class TextAndLinkParser(HTMLParser):
    """Collect visible text, headings, and links from a document."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.headings: list[str] = []
        self.text_chunks: list[str] = []
        self._current_tag = ""
        self._ignore_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._current_tag = tag.lower()
        if self._current_tag in {"script", "style", "noscript"}:
            self._ignore_depth += 1
        if self._current_tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if lowered in {"script", "style", "noscript"} and self._ignore_depth > 0:
            self._ignore_depth -= 1
        self._current_tag = ""

    def handle_data(self, data: str) -> None:
        if self._ignore_depth > 0:
            return
        cleaned = " ".join(unescape(data).split())
        if not cleaned:
            return
        if self._current_tag in {"h1", "h2", "h3"}:
            self.headings.append(cleaned)
        self.text_chunks.append(cleaned)


@dataclass(slots=True)
class ExtractedWebsiteData:
    """Raw extracted signals before summarization."""

    website: str
    brand_name: str
    title: str
    description: str
    headings: list[str]
    visible_text: str
    prices: list[str]
    emails: list[str]
    phones: list[str]
    social_links: dict[str, str]
    contact_links: list[str]
    shipping_detected: bool
    newsletter_detected: bool
    subscription_detected: bool
    faq_detected: bool
    reviews_detected: bool
    detected_platform: str
    tech_stack: list[str]
    trust_signals: list[str]


def derive_brand_name(title: str, headings: list[str], website: str) -> str:
    """Pick the most likely brand name."""

    if title:
        candidate = re.split(r"[\-|•|:]", title)[0].strip()
        if candidate:
            return candidate
    if headings:
        return headings[0][:80]
    netloc = urlparse(website).netloc.replace("www.", "")
    return netloc.split(".")[0].replace("-", " ").title()


def extract_social_links(website: str, links: list[str]) -> tuple[dict[str, str], list[str]]:
    """Split social and contact links."""

    social_domains = {
        "linkedin.com": "LinkedIn",
        "instagram.com": "Instagram",
        "facebook.com": "Facebook",
        "x.com": "X",
        "twitter.com": "Twitter",
        "youtube.com": "YouTube",
        "tiktok.com": "TikTok",
        "pinterest.com": "Pinterest",
    }
    social_links: dict[str, str] = {}
    contact_links: list[str] = []
    for raw_link in links:
        absolute = urljoin(website, raw_link)
        domain = urlparse(absolute).netloc.lower()
        matched = False
        for social_domain, label in social_domains.items():
            if social_domain in domain:
                social_links.setdefault(label, absolute)
                matched = True
                break
        if not matched and any(token in absolute.lower() for token in ("contact", "about", "support")):
            contact_links.append(absolute)
    return social_links, contact_links


def extract_trust_signals(text: str) -> list[str]:
    """Identify trust-building statements."""

    lowered = text.lower()
    candidates = {
        "Free shipping": ["free shipping"],
        "Secure checkout": ["secure checkout", "secure payment", "ssl secure"],
        "Easy returns": ["easy returns", "return policy", "hassle-free returns"],
        "Money-back guarantee": ["money-back", "guarantee"],
        "Customer reviews": ["reviews", "testimonials"],
        "Press mentions": ["featured in", "as seen in"],
    }
    return [name for name, markers in candidates.items() if any(marker in lowered for marker in markers)]


def extract_website_data(website: str, html: str) -> ExtractedWebsiteData:
    """Turn HTML into structured heuristic signals."""

    parser = TextAndLinkParser()
    parser.feed(html)
    visible_text = " ".join(parser.text_chunks)
    title_match = TITLE_RE.search(html)
    description_match = META_DESCRIPTION_RE.search(html)
    title = " ".join(unescape(title_match.group(1)).split()) if title_match else ""
    description = " ".join(unescape(description_match.group(1)).split()) if description_match else ""
    social_links, contact_links = extract_social_links(website, parser.links)
    trust_signals = extract_trust_signals(visible_text)

    return ExtractedWebsiteData(
        website=website,
        brand_name=derive_brand_name(title, parser.headings, website),
        title=title,
        description=description,
        headings=parser.headings[:20],
        visible_text=visible_text,
        prices=list(dict.fromkeys(PRICE_RE.findall(html)))[:8],
        emails=list(dict.fromkeys(EMAIL_RE.findall(html)))[:5],
        phones=list(dict.fromkeys(PHONE_RE.findall(html)))[:5],
        social_links=social_links,
        contact_links=contact_links[:5],
        shipping_detected=bool(SHIPPING_RE.search(visible_text)),
        newsletter_detected=bool(NEWSLETTER_RE.search(visible_text)),
        subscription_detected=bool(SUBSCRIPTION_RE.search(visible_text)),
        faq_detected=bool(FAQ_RE.search(visible_text)),
        reviews_detected=bool(REVIEW_RE.search(visible_text)),
        detected_platform=detect_platform(html),
        tech_stack=detect_stack_tools(html),
        trust_signals=trust_signals,
    )


def infer_industry_and_category(text: str) -> tuple[str, str]:
    """Infer broad industry and specific category."""

    lowered = text.lower()
    rules = [
        (("tea", "chai", "loose leaf"), ("Food & Beverage", "Tea Brand")),
        (("supplement", "vitamin", "wellness"), ("Health & Wellness", "Supplements")),
        (("fashion", "apparel", "clothing", "collection"), ("Fashion", "Apparel")),
        (("skincare", "serum", "beauty"), ("Beauty", "Skincare")),
        (("furniture", "home decor", "sofa"), ("Home", "Home Decor")),
        (("agency", "studio", "design services"), ("Services", "Agency")),
    ]
    for keywords, output in rules:
        if any(keyword in lowered for keyword in keywords):
            return output
    return "E-commerce", "General DTC"


def infer_target_audience(text: str) -> str:
    """Infer the target audience from page language."""

    lowered = text.lower()
    matches = []
    options = {
        "Gift buyers": ["gift", "gifting", "gift box"],
        "Health-conscious adults": ["wellness", "healthy", "organic", "natural"],
        "Premium shoppers": ["luxury", "premium", "crafted", "exclusive"],
        "Women shoppers": ["for her", "women"],
        "Men shoppers": ["for him", "men"],
        "Parents and families": ["family", "kids", "parents"],
    }
    for label, markers in options.items():
        if any(marker in lowered for marker in markers):
            matches.append(label)
    return ", ".join(matches[:3]) if matches else "General online consumers"


def infer_usp(headings: list[str], text: str) -> str:
    """Infer the strongest visible selling proposition."""

    combined = " ".join(headings[:5]) + " " + text[:1000]
    lowered = combined.lower()
    if "organic" in lowered:
        return "Organic positioning"
    if "handcrafted" in lowered or "artisanal" in lowered:
        return "Handcrafted positioning"
    if "gift" in lowered:
        return "Gift-led merchandising"
    if "subscription" in lowered:
        return "Retention-oriented recurring purchase model"
    if headings:
        return headings[0][:120]
    return "Brand positioning not confidently inferred"


def summarize_products(headings: list[str], description: str, text: str) -> str:
    """Create a compact product summary."""

    candidates = []
    for heading in headings:
        lowered = heading.lower()
        if any(token in lowered for token in ("shop", "collection", "tea", "kit", "bundle", "box")):
            candidates.append(heading)
    if candidates:
        return "; ".join(dict.fromkeys(candidates[:4]))
    if description:
        return description[:180]
    return text[:180].strip() if text else "Product details not confidently detected"


def summarize_pricing(prices: list[str]) -> str:
    """Summarize visible pricing signals."""

    if not prices:
        return "No clear price points detected"
    unique_prices = list(dict.fromkeys(prices))
    return ", ".join(unique_prices[:5])


def summarize_shipping(extracted: ExtractedWebsiteData) -> str:
    """Summarize shipping-related clues."""

    if extracted.shipping_detected:
        return "Shipping messaging detected on site"
    if extracted.contact_links:
        return "Shipping details not obvious on the main page"
    return "Shipping information not confidently detected"


def summarize_reviews(extracted: ExtractedWebsiteData) -> str:
    """Summarize reviews and social proof."""

    if extracted.reviews_detected and extracted.trust_signals:
        return "Reviews or testimonials appear to be present"
    if extracted.reviews_detected:
        return "Some review language detected"
    return "Reviews not obvious from the scanned page"


def summarize_faq(extracted: ExtractedWebsiteData) -> str:
    """Summarize FAQ availability."""

    return "FAQ or help content detected" if extracted.faq_detected else "No clear FAQ detected"


def summarize_contact_info(extracted: ExtractedWebsiteData) -> str:
    """Summarize available contact channels."""

    pieces = []
    if extracted.emails:
        pieces.append(f"Email: {extracted.emails[0]}")
    if extracted.phones:
        pieces.append(f"Phone: {extracted.phones[0]}")
    if extracted.contact_links:
        pieces.append(f"Contact page: {extracted.contact_links[0]}")
    if not pieces:
        return "No clear contact information detected"
    return " | ".join(pieces)


def summarize_newsletter(extracted: ExtractedWebsiteData) -> str:
    """Summarize newsletter presence."""

    return (
        "Newsletter or email capture likely present"
        if extracted.newsletter_detected
        else "Newsletter capture not obvious"
    )


def build_source_excerpt(text: str) -> str:
    """Create a compact source excerpt for AI prompts and logs."""

    words = text.split()
    return " ".join(words[:160])


def common_terms(text: str) -> list[str]:
    """Return common non-trivial terms for quick summaries."""

    stopwords = {
        "the",
        "and",
        "for",
        "with",
        "your",
        "from",
        "that",
        "this",
        "have",
        "you",
        "our",
        "are",
        "shop",
        "home",
        "about",
    }
    words = re.findall(r"[a-zA-Z]{4,}", text.lower())
    filtered = [word for word in words if word not in stopwords]
    return [word for word, _ in Counter(filtered).most_common(10)]
