type Listener = (topic: string, body: unknown) => void;

const listeners = new Set<Listener>();

/** Kênh phát nội bộ giữa handler mock và client realtime mock */
export const mockBus = {
  publish(topic: string, body: unknown): void {
    listeners.forEach((l) => l(topic, body));
  },
  listen(l: Listener): () => void {
    listeners.add(l);
    return () => listeners.delete(l);
  },
};
