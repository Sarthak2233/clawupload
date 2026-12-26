import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Iterable, List, TypeVar

from core.logger import get_logger

logger = get_logger(__name__)

T = TypeVar("T")
R = TypeVar("R")

def run_parallel(
    func: Callable[[T], R],
    items: Iterable[T],
    max_workers: int | None = None,
    desc: str = "Task",
) -> List[Any]:
    """
    Run a function over a list of items in parallel using ThreadPoolExecutor.
    
    Args:
        func: The function to execute.
        items: An iterable of items to pass to the function.
        max_workers: Maximum number of threads (defaults to CPU count * 2, max 8).
        desc: Description for logging.
        
    Returns:
        List of results in the same order as items.
    """
    items_list = list(items)
    if not items_list:
        return []
    
    if max_workers is None:
        max_workers = min(len(items_list), (os.cpu_count() or 4) * 2, 8)
    
    # Don't bother with thread overhead if only 1 item
    if len(items_list) == 1 or max_workers <= 1:
        return [func(item) for item in items_list]

    logger.info("Running %d %s(s) in parallel with %d thread workers", len(items_list), desc, max_workers)
    
    results: List[Any] = [None] * len(items_list)
    indexed_items = list(enumerate(items_list))
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(func, item): idx 
            for idx, item in indexed_items
        }
        
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                results[idx] = future.result()
            except Exception as exc:
                logger.error("%s index %d failed: %s", desc, idx, exc)
                results[idx] = None
                
    return results

