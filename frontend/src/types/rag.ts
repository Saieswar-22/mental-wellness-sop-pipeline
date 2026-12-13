export interface SOPIndexJob {
  id: string;
  sop_version_id?: string | null;
  job_type: string;
  status: string;
  index_version: string;
  embedding_model: string;
  embedding_dimension: number;
  similarity_metric: string;
  chunk_count: number;
  triggered_by_id?: string | null;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface RAGIndexStatus {
  index_available: boolean;
  active_index_version?: string | null;
  active_chunk_count: number;
  published_version_count: number;
  embedding_model: string;
  embedding_dimension: number;
  similarity_metric: string;
  similarity_threshold: number;
  storage_backend: string;
  last_job?: SOPIndexJob | null;
}

export interface RAGIntegrityReport {
  healthy: boolean;
  active_index_version?: string | null;
  faiss_vector_count: number;
  manifest_chunk_count: number;
  db_active_chunk_count: number;
  issues: string[];
}

export interface RAGErrorsResponse {
  failed_jobs: SOPIndexJob[];
  failed_versions: Array<{
    sop_version_id: string;
    sop_code: string;
    version_number: string;
    rag_index_status: string;
  }>;
}
