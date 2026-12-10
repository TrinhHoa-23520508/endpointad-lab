import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { attackApi } from '@/api/endpoints';
import { renderWithProviders } from '@/test/render';
import AttackPage from './AttackPage';

vi.mock('@/api/endpoints', () => ({
  attackApi: { heatmap: vi.fn() },
}));

const heatmap = vi.mocked(attackApi.heatmap);

describe('AttackPage', () => {
  beforeEach(() => {
    heatmap.mockReset();
    heatmap.mockImplementation(async (mode) => ({ mode, tactics: [], cells: [] }));
  });

  it('preselects coverage mode from ?mode=coverage in the URL', async () => {
    renderWithProviders(<AttackPage />, '/attack?mode=coverage');
    await waitFor(() => expect(heatmap).toHaveBeenCalled());
    expect(heatmap.mock.calls[0][0]).toBe('coverage');
  });

  it('defaults to count mode and switches when the user picks coverage', async () => {
    renderWithProviders(<AttackPage />, '/attack');
    await waitFor(() => expect(heatmap).toHaveBeenCalledWith('count', expect.anything()));
    await userEvent.click(screen.getByRole('radio', { name: /T3/ }));
    await waitFor(() => expect(heatmap).toHaveBeenCalledWith('coverage', expect.anything()));
  });
});
