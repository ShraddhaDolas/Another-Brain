export interface DocumentRecord {
  id: string;
  filename: string;
  pages: number;
  chunks: number;
  uploaded_at: string;
}

export interface SourceReference {
  filename: string;
  page: number | null;
  section?: string | null;
  excerpt: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  sources?: SourceReference[];
}
