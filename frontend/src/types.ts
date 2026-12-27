export type TaskStatus = 'CREATED' | 'RUNNING' | 'HUMAN_REVIEW' | 'PENDING_REVIEW' | 'DELIVERED' | 'FAILED' | 'TERMINATED'
export type WorkflowStage = string

export interface ApiResponse<T> { code: number; message: string; data: T; request_id: string }
export interface UserInfo { id: number; username: string; display_name: string; role: 'user' | 'admin' }
export interface LoginResult { access_token: string; token_type: 'bearer'; expires_in: number; user: UserInfo }
export interface Page<T> { items: T[]; page: number; page_size: number; total: number }
export interface HealthInfo {
  status: string; version: string; environment: string
  llm_configured: boolean; search_configured: boolean
  llm_model?: string; max_revision_rounds?: number
}
export interface TaskRequirements { style: string; target_length: number; focus: string[] }
export interface TaskCreateRequest { topic: string; description: string; requirements: TaskRequirements }
export interface TaskSummary { task_id: string; topic: string; status: TaskStatus; current_stage: WorkflowStage; created_at: string; updated_at: string }
export interface EditorialPlan {
  topic_analysis: string
  reporting_angles: string[]
  research_tasks: string[]
  article_outline: string[]
  verification_points: string[]
}
export interface ReportSummary { report_id: string; article_version: number; overall_result?: string; result?: string }
export interface DeliverySummary { package_id: string; article_version: number; prepared_at: string }
export interface ErrorInfo { code: string; message: string; retryable?: boolean; details?: Record<string, unknown> }
export interface TaskDetail extends TaskSummary {
  description: string; requirements: TaskRequirements; paused: boolean; revision_round: number
  interface_retry_counts: Record<string, number>; editor_source_issues?: string[]; article_version: number | null
  latest_fact_check: ReportSummary | null; latest_special_check: ReportSummary | null
  delivery: DeliverySummary | null; error: ErrorInfo | null
  editorial_plan?: EditorialPlan | null
}
export interface ArticleVersionSummary { task_id: string; article_id: string; version_number: number; title: string; editor_name: string; change_summary: string; created_at: string }
export interface ArticleVersion extends ArticleVersionSummary { content: string }
export interface ExecutionLogEntry { log_id: string; task_id: string; agent_name: string; status: string; input_summary?: string | null; output_summary?: string | null; error_message?: string | null; started_at: string; finished_at?: string | null }
export interface DeliveryPackage { package_id: string; task_id: string; article_id: string; article_version: number; fact_check_report_id: string; special_check_report_id: string; source_ids: string[]; prepared_at: string; note?: string | null }
export interface SourceEvidence { source_id: string; url?: string | null; document_id?: string | null; supporting_excerpt: string }
export interface VerificationClaim { claim: string; result: string; evidence: SourceEvidence[]; reason: string }
export interface FactCheckReport { report_id: string; article_id: string; article_version: number; overall_result: string; claims: VerificationClaim[]; issues: string[]; recommendation?: string | null; created_at: string }
export interface SpecialCheckIssue { category: string; severity: string; description: string; suggestion?: string | null }
export interface SpecialCheckReport { report_id: string; task_id: string; article_id: string; article_version: number; result: string; summary: string; issues: SpecialCheckIssue[]; checked_at: string }
export interface KnowledgeDocument { document_id: string; filename: string; file_type: string; file_size: number; status: string; page_count?: number | null; chunk_count: number; error_message?: string | null; created_at: string }
export interface KnowledgeDocumentDetail extends KnowledgeDocument { content: string; truncated: boolean }
export interface KnowledgeSearchResult { document_id: string; filename: string; chunk_id: string; chunk_index: number; snippet: string; score: number; file_type: string; created_at: string }
