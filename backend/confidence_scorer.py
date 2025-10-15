"""
Confidence Scoring System
Calculates confidence scores (0-100%) based on retrieval quality and source fidelity
"""
from typing import List, Dict
import numpy as np


class ConfidenceScorer:
    """Calculate confidence scores for RAG answers"""
    
    # Source quality weights
    SOURCE_WEIGHTS = {
        'semantic_scholar_pdf': 1.0,
        'arxiv_pdf': 0.95,
        'metadata': 0.5,
        'gemini_reasoning': 0.3
    }
    
    @staticmethod
    def calculate_confidence(
        source_type: str,
        retrieval_scores: List[float] = None,
        answer_length: int = 0,
        question_length: int = 0,
        chunks_used: int = 0
    ) -> int:
        """
        Calculate overall confidence score (0-100%)
        
        Args:
            source_type: Type of source used (semantic_scholar_pdf, arxiv_pdf, metadata, gemini_reasoning)
            retrieval_scores: List of similarity scores from vector search
            answer_length: Length of generated answer
            question_length: Length of user question
            chunks_used: Number of document chunks used
        
        Returns:
            Confidence score (0-100)
        """
        
        # Base score from source quality
        source_score = ConfidenceScorer.SOURCE_WEIGHTS.get(source_type, 0.3) * 100
        
        # Retrieval quality score
        retrieval_score = 0
        if retrieval_scores and len(retrieval_scores) > 0:
            # Average of top retrieval scores
            avg_score = np.mean(retrieval_scores)
            # Normalize to 0-100
            retrieval_score = min(avg_score * 100, 100)
        else:
            # No retrieval (metadata or Gemini only)
            if source_type in ['metadata', 'gemini_reasoning']:
                retrieval_score = 50  # Medium confidence for non-retrieval sources
        
        # Answer completeness score
        completeness_score = 0
        if answer_length > 0 and question_length > 0:
            # Longer, detailed answers get higher scores
            # But not too long (might be rambling)
            ratio = answer_length / max(question_length, 1)
            if ratio >= 5 and ratio <= 30:  # Sweet spot
                completeness_score = 100
            elif ratio < 5:
                completeness_score = ratio * 20  # Scale up
            else:
                completeness_score = max(100 - (ratio - 30) * 2, 50)  # Penalize excessive length
        
        # Chunk usage score
        chunk_score = 0
        if chunks_used > 0:
            # More chunks = more context = higher confidence
            chunk_score = min(chunks_used * 20, 100)
        
        # Weighted combination
        if source_type in ['semantic_scholar_pdf', 'arxiv_pdf']:
            # PDF sources: Heavy weight on retrieval
            final_score = (
                source_score * 0.3 +
                retrieval_score * 0.4 +
                completeness_score * 0.2 +
                chunk_score * 0.1
            )
        elif source_type == 'metadata':
            # Metadata: Balanced
            final_score = (
                source_score * 0.4 +
                completeness_score * 0.4 +
                retrieval_score * 0.2
            )
        else:  # gemini_reasoning
            # Gemini reasoning: Lower confidence, focus on completeness
            final_score = (
                source_score * 0.5 +
                completeness_score * 0.5
            )
        
        # Ensure score is between 0-100
        return int(max(0, min(final_score, 100)))
    
    @staticmethod
    def get_confidence_label(score: int) -> str:
        """Get human-readable confidence label"""
        if score >= 80:
            return "High Confidence"
        elif score >= 60:
            return "Medium-High Confidence"
        elif score >= 40:
            return "Medium Confidence"
        elif score >= 20:
            return "Low-Medium Confidence"
        else:
            return "Low Confidence"
    
    @staticmethod
    def should_show_disclaimer(score: int, source_type: str) -> bool:
        """Determine if a disclaimer should be shown"""
        if source_type == 'gemini_reasoning':
            return True
        if score < 40:
            return True
        return False
