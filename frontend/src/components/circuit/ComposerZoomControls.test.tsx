import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'

const zoomInMock = vi.fn()
const zoomOutMock = vi.fn()
const zoomToMock = vi.fn()
const fitViewMock = vi.fn()
let currentZoom = 1

vi.mock('@xyflow/react', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@xyflow/react')>()
  return {
    ...actual,
    useReactFlow: () => ({
      zoomIn: zoomInMock,
      zoomOut: zoomOutMock,
      zoomTo: zoomToMock,
      fitView: fitViewMock,
    }),
    useViewport: () => ({ x: 0, y: 0, zoom: currentZoom }),
  }
})

import { ComposerZoomControls } from './CircuitEditor'

describe('ComposerZoomControls', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    currentZoom = 1
  })

  it('triggers zoomIn, zoomOut, 100% reset, and fitView actions cleanly', () => {
    currentZoom = 1.25
    render(<ComposerZoomControls />)

    expect(screen.getByRole('toolbar', { name: /magnification controls/i })).toBeInTheDocument()
    const resetBtn = screen.getByRole('button', { name: /Current zoom 125%/i })
    expect(resetBtn).toHaveTextContent('125%')

    fireEvent.click(screen.getByRole('button', { name: 'Zoom out' }))
    expect(zoomOutMock).toHaveBeenCalledWith({ duration: 150 })

    fireEvent.click(resetBtn)
    expect(zoomToMock).toHaveBeenCalledWith(1, { duration: 150 })

    fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }))
    expect(zoomInMock).toHaveBeenCalledWith({ duration: 150 })

    fireEvent.click(screen.getByRole('button', { name: 'Fit circuit to view' }))
    expect(fitViewMock).toHaveBeenCalledWith({ padding: 0.2, duration: 200 })
  })

  it('disables Zoom out at minZoom (30%) and Zoom in at maxZoom (200%)', () => {
    currentZoom = 0.3
    const { rerender } = render(<ComposerZoomControls />)
    expect(screen.getByRole('button', { name: 'Zoom out' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Zoom in' })).not.toBeDisabled()

    currentZoom = 2
    rerender(<ComposerZoomControls />)
    expect(screen.getByRole('button', { name: 'Zoom in' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Zoom out' })).not.toBeDisabled()
  })
})
