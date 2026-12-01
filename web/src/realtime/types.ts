export type ConnectionStatus = 'idle' | 'connecting' | 'connected' | 'reconnecting';

export type MessageHandler = (body: unknown) => void;

export interface RealtimeClient {
  start(): void;
  stop(): void;
  subscribe(topic: string, handler: MessageHandler): () => void;
  onStatusChange(listener: (status: ConnectionStatus) => void): () => void;
  /** Gọi sau khi kết nối lại thành công (không gọi ở lần kết nối đầu) – dùng để tải lại REST */
  onReconnected(listener: () => void): () => void;
}
