import React from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { App } from '../App';

// Polyfill ResizeObserver for Recharts inside jsdom
class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
(globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
  MockResizeObserver as unknown as typeof ResizeObserver;

const { mockRunSimulation } = vi.hoisted(() => ({
  mockRunSimulation: vi.fn(),
}));

function makeRollout(tempOffsetK = 0): number[][][][] {
  return Array.from({ length: 10 }, () => [
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 300.15 + tempOffsetK)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 3.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 101200)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 45.0)),
  ]);
}

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>();
  const sampleInitState = Array.from({ length: 3 }, () => [
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 300.15)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 3.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 101200)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 45.0)),
  ]);
  return {
    ...actual,
    checkHealth: vi.fn().mockResolvedValue({ status: 'ready', model_name: 'MonsoonVerse' }),
    fetchSampleWindows: vi.fn().mockResolvedValue([
      {
        id: 0,
        label: 'Monsoon Season (Jul)',
        init_states: sampleInitState,
        doy_sincos: [-0.2, -0.98],
      },
    ]),
    fetchDbStatus: vi.fn().mockResolvedValue({ connected: false, provider: 'neon', mode: 'offline-disabled' }),
    fetchSystemStatus: vi.fn().mockResolvedValue({
      fastapi: 'operational',
      model_loaded: true,
      model_name: 'MonsoonVerse-LocalResNet-v4',
      active_variant: 'local_resnet_v4',
      inference_mode: 'cpu-offline',
      assets_present: true,
      climatology_loaded: false,
      neon: { connected: false, provider: 'neon', mode: 'offline-disabled' },
    }),
    fetchSavedSimulations: vi.fn().mockResolvedValue({ enabled: false, runs: [], total: 0 }),
    runSimulation: (...args: unknown[]) => mockRunSimulation(...args),
  };
});

describe('Simulation Lifecycle & Duplicate Submission Guard', () => {
  it('transitions Ready -> Running -> Success, blocks duplicate runs, and preserves config on error', async () => {
    let resolvePending!: (val: { rollout: number[][][][]; inference_ms: number }) => void;
    mockRunSimulation.mockResolvedValue({ rollout: makeRollout(), inference_ms: 48.5 });

    render(<App />);
    await waitFor(() =>
      expect(screen.getAllByText('MonsoonVerse-LocalResNet-v4').length).toBeGreaterThanOrEqual(1),
    );
    await waitFor(() =>
      expect(screen.getByLabelText('Overview scenario')).toBeInTheDocument(),
    );

    // Switch scenario to monsoon_stall before running again
    const scenarioSelect = screen.getByLabelText('Overview scenario') as HTMLSelectElement;
    fireEvent.change(scenarioSelect, { target: { value: 'monsoon_stall' } });

    // Trigger explicit manual run with controlled promise to verify duplicate guard while Running
    mockRunSimulation.mockReset();
    mockRunSimulation.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePending = resolve;
        }),
    );

    const runBtn = screen.getByRole('button', { name: /Run New Simulation/i });
    const callsBefore = mockRunSimulation.mock.calls.length;
    fireEvent.click(runBtn);
    await waitFor(() => expect(runBtn).toBeDisabled());
    // Clicking again while running must not enqueue extra request
    fireEvent.click(runBtn);
    expect(mockRunSimulation.mock.calls.length - callsBefore).toBe(1);

    // Complete Prime call, then Perturbed call
    await act(async () => {
      resolvePending({ rollout: makeRollout(), inference_ms: 42.0 });
    });
    await waitFor(() => expect(mockRunSimulation.mock.calls.length - callsBefore).toBe(2));
    await act(async () => {
      resolvePending({ rollout: makeRollout(1.2), inference_ms: 51.3 });
    });

    await waitFor(() =>
      expect(screen.getAllByText(/Simulation Complete: Arabian Sea Monsoon Stall/i).length).toBeGreaterThanOrEqual(1),
    );

    // Failure path: preserve selected scenario ('monsoon_stall') and show error state
    mockRunSimulation.mockRejectedValueOnce(new Error('Simulated 503 Timeout'));
    fireEvent.click(screen.getByRole('button', { name: /Run New Simulation/i }));
    await waitFor(() =>
      expect(screen.getByText(/Backend \/ Simulation Error/i)).toBeInTheDocument(),
    );
    expect((screen.getByLabelText('Overview scenario') as HTMLSelectElement).value).toBe('monsoon_stall');
  }, 15000);
});
