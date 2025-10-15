"""
Multi-Paper Comparison Service
Enables comparison, contrast, synthesis across multiple research papers
"""
import asyncio
from typing import List, Dict
import google.generativeai as genai
import os
from dotenv import load_dotenv
from enhanced_rag_service import (
    vector_stores, 
    extract_citation_info,
    embedding_model
)
from confidence_scorer import ConfidenceScorer
import numpy as np

load_dotenv()


async def compare_multiple_papers(
    paper_ids: List[str],
    papers_info: List[Dict],
    comparison_query: str
) -> Dict:
    """
    Compare multiple papers on a specific aspect
    
    Args:
        paper_ids: List of paper IDs to compare
        papers_info: List of paper metadata dicts
        comparison_query: What to compare (e.g., "methodologies", "results", "limitations")
    
    Returns:
        {
            'comparison': str (synthesized comparison),
            'confidence': int,
            'sources_used': List[str],
            'papers_analyzed': List[Dict] (title, citation, source_type)
        }
    """
    
    try:
        if not paper_ids or len(paper_ids) < 2:
            return {
                'comparison': "Error: At least 2 papers required for comparison",
                'confidence': 0,
                'sources_used': [],
                'papers_analyzed': []
            }
        
        # Collect data from each paper
        paper_contexts = []
        papers_analyzed = []
        all_source_types = []
        all_retrieval_scores = []
        
        for i, paper_id in enumerate(paper_ids):
            vector_store = vector_stores.get(paper_id)
            
            if not vector_store:
                # Paper not found, skip
                continue
            
            paper_info = papers_info[i] if i < len(papers_info) else vector_store.paper_info
            citation = extract_citation_info(paper_info)
            source_type = vector_store.source_type
            
            # Retrieve relevant chunks for the comparison query
            chunks, scores, metadata = vector_store.similarity_search(comparison_query, k=3)
            
            if chunks:
                context = "\n".join(chunks)
                paper_contexts.append({
                    'paper_id': paper_id,
                    'title': paper_info.get('title', ''),
                    'citation': citation,
                    'source_type': source_type,
                    'context': context,
                    'retrieval_scores': scores
                })
                
                papers_analyzed.append({
                    'title': paper_info.get('title', ''),
                    'citation': citation,
                    'source_type': source_type
                })
                
                all_source_types.append(source_type)
                all_retrieval_scores.extend(scores)
        
        if len(paper_contexts) < 2:
            return {
                'comparison': "Error: Could not load enough papers for comparison. Please ensure papers are fetched first.",
                'confidence': 0,
                'sources_used': [],
                'papers_analyzed': []
            }
        
        # Build comparison prompt
        comparison_context = ""
        for i, pc in enumerate(paper_contexts, 1):
            comparison_context += f"\n{'='*60}\n"
            comparison_context += f"PAPER {i}: {pc['title']}\n"
            comparison_context += f"Citation: {pc['citation']}\n"
            comparison_context += f"Source Quality: {pc['source_type']}\n"
            comparison_context += f"\nRelevant Excerpts:\n{pc['context']}\n"
        
        prompt = f"""You are PaperLens, an AI research assistant. Compare and contrast the following research papers based on the user's query.

{comparison_context}

{'='*60}

Comparison Query: {comparison_query}

Instructions:
1. Provide a comprehensive comparison highlighting:
   - Key similarities and differences
   - Methodological approaches (if relevant)
   - Main findings and conclusions
   - Strengths and limitations of each
   - Any contradictions or agreements

2. Use inline citations for each claim:
   {', '.join([pc['citation'] for pc in paper_contexts])}

3. Quote exact passages when making specific claims

4. If papers use different source types (PDF vs metadata), note the quality difference

5. Structure your comparison clearly with sections

6. Be objective and evidence-based

Comparison:"""
        
        # Call Gemini for synthesis
        api_key = os.getenv('GOOGLE_GEMINI_API_KEY')
        if not api_key:
            return {
                'comparison': "Error: GOOGLE_GEMINI_API_KEY not configured",
                'confidence': 0,
                'sources_used': [],
                'papers_analyzed': []
            }
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            system_instruction="You are PaperLens. Provide detailed, citation-rich comparisons of research papers. Be precise and objective."
        )
        
        response = await asyncio.to_thread(model.generate_content, prompt)
        comparison_text = response.text
        
        # Calculate confidence based on sources
        # Use the highest quality source as baseline
        source_quality_order = ['semantic_scholar_pdf', 'arxiv_pdf', 'metadata', 'gemini_reasoning']
        best_source = min(
            all_source_types,
            key=lambda s: source_quality_order.index(s) if s in source_quality_order else 99
        )
        
        confidence = ConfidenceScorer.calculate_confidence(
            source_type=best_source,
            retrieval_scores=all_retrieval_scores if all_retrieval_scores else None,
            answer_length=len(comparison_text),
            question_length=len(comparison_query),
            chunks_used=len(paper_contexts) * 3  # Approximate
        )
        
        # Add metadata disclaimer if any paper uses only metadata
        if 'metadata' in all_source_types:
            comparison_text += "\n\n⚠️ Note: One or more papers in this comparison were analyzed using metadata only (abstract/title), as full text was unavailable. This may limit the depth of comparison."
            confidence = max(confidence - 15, 20)  # Reduce confidence
        
        return {
            'comparison': comparison_text,
            'confidence': confidence,
            'confidence_label': ConfidenceScorer.get_confidence_label(confidence),
            'sources_used': list(set(all_source_types)),
            'papers_analyzed': papers_analyzed,
            'papers_count': len(paper_contexts)
        }
        
    except Exception as e:
        print(f"[ERROR] Multi-paper comparison failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            'comparison': f"Error during comparison: {str(e)}",
            'confidence': 0,
            'sources_used': [],
            'papers_analyzed': []
        }


async def synthesize_across_papers(
    paper_ids: List[str],
    papers_info: List[Dict],
    synthesis_query: str
) -> Dict:
    """
    Synthesize information across multiple papers
    Similar to comparison but focuses on building a unified understanding
    """
    
    # Collect contexts from all papers
    all_chunks = []
    all_scores = []
    all_citations = []
    source_types = []
    
    for i, paper_id in enumerate(paper_ids):
        vector_store = vector_stores.get(paper_id)
        
        if not vector_store:
            continue
        
        paper_info = papers_info[i] if i < len(papers_info) else vector_store.paper_info
        citation = extract_citation_info(paper_info)
        
        # Retrieve relevant chunks
        chunks, scores, metadata = vector_store.similarity_search(synthesis_query, k=3)
        
        if chunks:
            for j, chunk in enumerate(chunks):
                all_chunks.append({
                    'text': chunk,
                    'citation': citation,
                    'score': scores[j] if j < len(scores) else 0,
                    'source_type': vector_store.source_type
                })
                all_scores.append(scores[j] if j < len(scores) else 0)
            
            all_citations.append(citation)
            source_types.append(vector_store.source_type)
    
    if not all_chunks:
        return {
            'synthesis': "Error: No information found across papers",
            'confidence': 0,
            'sources_used': [],
            'papers_used': []
        }
    
    # Sort chunks by relevance score
    all_chunks.sort(key=lambda x: x['score'], reverse=True)
    
    # Take top chunks (max 10 to avoid context overflow)
    top_chunks = all_chunks[:10]
    
    # Build synthesis context
    synthesis_context = ""
    for chunk in top_chunks:
        synthesis_context += f"\nFrom {chunk['citation']} [{chunk['source_type']}]:\n{chunk['text']}\n"
    
    prompt = f"""You are PaperLens. Synthesize information from multiple research papers to answer the query.

Context from multiple papers:
{synthesis_context}

Query: {synthesis_query}

Instructions:
1. Provide a unified, coherent answer drawing from all papers
2. Use inline citations: {', '.join(all_citations)}
3. Highlight where papers agree or disagree
4. Note any gaps or limitations in the available information
5. Provide a comprehensive synthesis, not just a summary

Synthesis:"""
    
    # Generate synthesis
    api_key = os.getenv('GOOGLE_GEMINI_API_KEY')
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name='gemini-2.0-flash-exp',
        system_instruction="You are PaperLens. Synthesize information from multiple sources with proper citations."
    )
    
    response = await asyncio.to_thread(model.generate_content, prompt)
    synthesis_text = response.text
    
    # Calculate confidence
    best_source = min(source_types, key=lambda s: ['semantic_scholar_pdf', 'arxiv_pdf', 'metadata'].index(s) if s in ['semantic_scholar_pdf', 'arxiv_pdf', 'metadata'] else 99)
    
    confidence = ConfidenceScorer.calculate_confidence(
        source_type=best_source,
        retrieval_scores=all_scores,
        answer_length=len(synthesis_text),
        question_length=len(synthesis_query),
        chunks_used=len(top_chunks)
    )
    
    return {
        'synthesis': synthesis_text,
        'confidence': confidence,
        'confidence_label': ConfidenceScorer.get_confidence_label(confidence),
        'sources_used': list(set(source_types)),
        'papers_used': len(set([chunk['citation'] for chunk in top_chunks]))
    }
