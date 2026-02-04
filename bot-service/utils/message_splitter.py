import logging

def split_long_message(text: str, max_length: int = 3500) -> list:
    """
    Split a long text into chunks that are safe for Telegram's message limit.
    Telegram's limit is 4096 chars, but we use 3500 to be safe with formatting.
    """
    logging.info(f"AI response length: {len(text)} characters")
    
    if not text or len(text) <= max_length:
        return [text]
    
    chunks = []
    current_chunk = ""
    
    # Simple split by paragraphs first (better for readability)
    paragraphs = text.split('\n')
    
    for paragraph in paragraphs:
        # If adding this paragraph would exceed limit, save current chunk and start new
        if len(current_chunk) + len(paragraph) + 1 > max_length:
            if current_chunk:  # Don't add empty chunks
                chunks.append(current_chunk.strip())
            current_chunk = paragraph
        else:
            # Add paragraph to current chunk
            if current_chunk:
                current_chunk += '\n' + paragraph
            else:
                current_chunk = paragraph
    
    # Add the last chunk if it exists
    if current_chunk.strip():
        chunks.append(current_chunk.strip())
    
    # If we still have chunks that are too long (edge case), split by sentences
    final_chunks = []
    for chunk in chunks:
        if len(chunk) > max_length:
            # Split by approximate length
            for i in range(0, len(chunk), max_length):
                final_chunks.append(chunk[i:i+max_length])
        else:
            final_chunks.append(chunk)
    
    return final_chunks
