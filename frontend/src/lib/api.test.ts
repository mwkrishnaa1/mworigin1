import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

describe('API validation errors', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows field paths and messages from backend validation details', async () => {
    vi.stubGlobal('document', { cookie: '' })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(
      JSON.stringify({
        error: {
          code: 'validation_error',
          message: 'Request validation failed',
          details: [
            { loc: ['body', 'username'], msg: 'Field required' },
            { loc: ['body', 'platforms', 0, 'url'], msg: 'Use a supported HTTPS social profile URL' },
          ],
        },
      }),
      { status: 422, headers: { 'Content-Type': 'application/json' } },
    )))

    await expect(api.post('/auth/creator/register', {})).rejects.toMatchObject({
      message: 'username: Field required; platforms.0.url: Use a supported HTTPS social profile URL',
      status: 422,
      code: 'validation_error',
    })
  })
})
