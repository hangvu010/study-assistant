# 450 token cho một đoạn, 60 token gối lên đoạn sau.
# Cửa sổ này đủ một ý trong giáo trình mà vẫn vừa bộ nhớ của Qwen3-1.7B.
CHUNK_SIZE = 450
CHUNK_OVERLAP = 60

# Hằng số k trong bài Reciprocal Rank Fusion (Cormack, Clarke, Buettcher, SIGIR 2009).
RRF_K = 60

# Số đoạn đưa vào prompt. Nhiều hơn dễ tràn cửa sổ ngữ cảnh của model 1.7B.
MAX_HITS = 4
