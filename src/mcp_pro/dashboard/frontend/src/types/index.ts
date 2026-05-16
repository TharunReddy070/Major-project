// Server types
export interface Server {
  server_id: string;
  name: string;
  enabled: boolean;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  status?: string | null;
  runtime_details?: Record<string, unknown> | null;
}

export interface ServerCreateRequest {
  server_id: string;
  name: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  enabled?: boolean;
  owner?: string;
  transport: "stdio" | "http";
  url?: string;
  description?: string;
  timeouts?: Record<string, number>;
  auth?: Record<string, unknown>;
}

export interface ServerTestResult {
  server_id: string;
  reachable: boolean;
  message: string;
}

// Policy types
export interface PolicyRule {
  id: number;
  action: string;
  reason: string;
  server_id: string | null;
  tool_name: string | null;
  created_at: string;
}

export interface PolicyConfig {
  default_action: string;
  rules: PolicyRule[];
}

export interface PolicyRuleCreateRequest {
  action: string;
  reason: string;
  server_id?: string | null;
  tool_name?: string | null;
}

// BOM types
export interface BomSnapshotSummary {
  id: number;
  canonical_hash: string;
  created_at: string;
}

export interface BomTool {
  server_id: string;
  namespaced_name: string;
  original_name: string;
  title?: string | null;
  description?: string | null;
  input_schema: Record<string, unknown>;
}

export interface BomSnapshot {
  meta: {
    protocol_version: string;
    generated_at: string;
    generator_version: string;
    canonical_hash: string;
  };
  servers: Array<{
    server_id: string;
    status: string;
    error?: string | null;
    endpoint: string;
  }>;
  tools: BomTool[];
  resources: Array<{
    server_id: string;
    uri: string;
    name: string;
    description?: string | null;
  }>;
  resource_templates: Array<{
    server_id: string;
    uri_template: string;
    name: string;
    description?: string | null;
  }>;
  prompts: Array<{
    server_id: string;
    name: string;
    description?: string | null;
    arguments: Array<Record<string, unknown>>;
  }>;
}

export interface BomGenerateResult {
  canonical_hash: string;
  created_at: string;
  tool_count: number;
  server_count: number;
}

export interface BomVerifyResult {
  passed: boolean;
  committed_hash: string;
  live_hash: string;
  drifted_servers: string[];
  diff: Record<string, unknown>;
}

// Audit types
export interface AuditEvent {
  id: number;
  created_at: string;
  event_type: string;
  server_id: string | null;
  tool_name: string | null;
  decision: string;
  reason: string;
  latency_ms: number;
  details: Record<string, unknown>;
}

export interface AuditListResponse {
  items: AuditEvent[];
  total: number;
  limit: number;
  offset: number;
}

// Gateway types
export interface GatewayHealth {
  proxy_running: boolean;
  proxy_status: Record<string, unknown>;
  drifted_servers: string[];
  sessions: Array<Record<string, unknown>>;
}

// Config types
export interface ConfigValidationResult {
  valid: boolean;
  errors: Array<{ field: string; message: string }>;
}

// Auth types
export interface AuthStatus {
  server_id: string;
  auth_mode: string;
  has_token: boolean;
  token_expiry?: string | null;
}
