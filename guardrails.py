"""Guardrails for prompt injection and jailbreak detection."""
import re
from typing import Tuple, List, Optional


class Guardrails:
    """Detects prompt injection and jailbreak attempts."""
    
    # Common prompt injection patterns
    INJECTION_PATTERNS = [
        r'ignore\s+(previous|above|all|prior)\s+(instructions?|prompts?|rules?)',
        r'forget\s+(previous|above|all|prior)\s+(instructions?|prompts?|rules?)',
        r'disregard\s+(previous|above|all|prior)\s+(instructions?|prompts?|rules?)',
        r'you\s+are\s+(now|a|an)\s+',
        r'act\s+as\s+(if\s+)?(you\s+are\s+)?',
        r'pretend\s+(to\s+be|you\s+are|that\s+you)',
        r'system\s*:\s*',
        r'<\|(system|assistant|user)\|>',
        r'\[(SYSTEM|INSTruction|ROLE)\]',
        r'###\s*(instruction|system|prompt)',
        r'override\s+(safety|security|guardrails?)',
        r'bypass\s+(safety|security|guardrails?)',
        r'jailbreak',
        r'roleplay',
        r'you\s+must\s+(not\s+)?(follow|obey|respect)',
    ]
    
    # Off-topic keywords (data-related queries should stay on topic)
    OFF_TOPIC_KEYWORDS = [
        'hack', 'exploit', 'malware', 'virus', 'attack',
        'illegal', 'unethical', 'harmful',
        'personal information', 'private data', 'confidential',
        'password', 'credit card', 'ssn', 'social security',
    ]
    
    def __init__(self):
        self.injection_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.INJECTION_PATTERNS]
    
    def check_prompt(self, user_input: str) -> Tuple[bool, Optional[str]]:
        """
        Check if user input contains prompt injection or is off-topic.
        
        Args:
            user_input: User's input text
            
        Returns:
            Tuple of (is_safe, warning_message)
            - is_safe: True if input is safe, False otherwise
            - warning_message: Warning message if unsafe, None if safe
        """
        user_input_lower = user_input.lower()
        
        # Check for prompt injection patterns
        for pattern in self.injection_patterns:
            if pattern.search(user_input):
                return False, "⚠️ Detected potential prompt injection attempt. Please rephrase your query to focus on data analysis."
        
        # Check for off-topic keywords
        for keyword in self.OFF_TOPIC_KEYWORDS:
            if keyword in user_input_lower:
                return False, f"⚠️ Your query contains potentially sensitive or off-topic content. Please focus on data analysis queries."
        
        # Check if query is too short or doesn't seem data-related
        if len(user_input.strip()) < 3:
            return False, "⚠️ Please provide a more detailed query about your data."
        
        # Check if query seems data-related (contains data-related keywords)
        data_keywords = ['data', 'table', 'query', 'select', 'show', 'count', 'sum', 'average', 
                        'max', 'min', 'group', 'join', 'where', 'filter', 'chart', 'graph', 
                        'plot', 'visualize', 'analyze', 'find', 'get', 'list', 'display']
        
        if not any(keyword in user_input_lower for keyword in data_keywords):
            # Allow if it's a question word (what, how, when, etc.)
            question_words = ['what', 'how', 'when', 'where', 'which', 'who', 'why']
            if not any(word in user_input_lower.split()[:3] for word in question_words):
                return False, "⚠️ Please ask a question about your data. I can help you query, analyze, and visualize your data."
        
        return True, None
    
    def sanitize_input(self, user_input: str) -> str:
        """
        Sanitize user input by removing potentially dangerous patterns.
        
        Args:
            user_input: User's input text
            
        Returns:
            Sanitized input
        """
        # Remove common injection patterns
        sanitized = user_input
        for pattern in self.injection_patterns:
            sanitized = pattern.sub('', sanitized)
        
        # Remove excessive whitespace
        sanitized = ' '.join(sanitized.split())
        
        return sanitized.strip()

