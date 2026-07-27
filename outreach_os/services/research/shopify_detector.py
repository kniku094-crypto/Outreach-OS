"""Detect e-commerce platform and related stack signals."""

from __future__ import annotations


SHOPIFY_MARKERS = [
    "cdn.shopify.com",
    "shopify-payment-button",
    "shopify.section",
    "x-shopify",
    "myshopify.com",
]
WOOCOMMERCE_MARKERS = [
    "woocommerce",
    "wp-content/plugins/woocommerce",
    "wp-json/wc/",
]
BIGCOMMERCE_MARKERS = [
    "cdn11.bigcommerce.com",
    "stencil-utils",
    "bigcommerce",
]


def detect_platform(html: str) -> str:
    """Infer the storefront platform from HTML markers."""

    lowered = html.lower()
    if any(marker in lowered for marker in SHOPIFY_MARKERS):
        return "Shopify"
    if any(marker in lowered for marker in WOOCOMMERCE_MARKERS):
        return "WooCommerce"
    if any(marker in lowered for marker in BIGCOMMERCE_MARKERS):
        return "BigCommerce"
    if "squarespace" in lowered:
        return "Squarespace"
    if "wix" in lowered:
        return "Wix"
    return "Unknown"


def detect_stack_tools(html: str) -> list[str]:
    """Extract common SaaS/app/tool signals from HTML."""

    lowered = html.lower()
    candidates = {
        "Klaviyo": ["klaviyo"],
        "Yotpo": ["yotpo"],
        "Judge.me": ["judge.me", "judgeme"],
        "Recharge": ["recharge", "rechargecdn"],
        "Mailchimp": ["mailchimp"],
        "Hotjar": ["hotjar"],
        "Meta Pixel": ["facebook pixel", "connect.facebook.net/en_us/fbevents.js"],
        "Google Analytics": ["googletagmanager", "google-analytics", "gtag("],
    }
    return [name for name, markers in candidates.items() if any(marker in lowered for marker in markers)]
