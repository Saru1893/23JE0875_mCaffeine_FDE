import { ChangeEvent, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, apiError } from '../services/api'
import type { UploadResult } from '../types'
import { Button, Card } from '../components/ui'

export function UploadPage() {
  const nav = useNavigate()
  const fileRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    setFile(e.target.files?.[0] ?? null)
    setError('')
  }

  const submit = async () => {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      const r = await api.post<UploadResult>('/purchase-orders/upload', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      const res = r.data
      // Carry extraction + storage path into the review form via router state
      nav('/pos/new', {
        state: {
          pdf_storage_path: res.pdf_storage_path,
          extraction_method: res.extraction_method,
          extracted: res.extracted,
          unreadableMessage: res.readable ? null : res.message,
        },
      })
    } catch (err) {
      setError(apiError(err))
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-xl">
      <Card className="p-6">
        <h1 className="mb-1 text-lg font-semibold">Upload Purchase Order PDF</h1>
        <p className="mb-4 text-sm text-slate-500">
          Digital PDFs (max 5 MB) are read automatically. Scanned or garbled PDFs will be flagged for manual entry.
        </p>
        <div
          className="cursor-pointer rounded-xl border-2 border-dashed border-slate-300 p-8 text-center hover:border-brand-400"
          onClick={() => fileRef.current?.click()}
        >
          <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={onFile} />
          {file ? (
            <p className="text-sm font-medium text-slate-700">{file.name} <span className="text-slate-400">({(file.size / 1024).toFixed(0)} KB)</span></p>
          ) : (
            <p className="text-sm text-slate-500">Click to choose a PDF file</p>
          )}
        </div>
        {error && <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="mt-4 flex gap-3">
          <Button onClick={submit} disabled={!file || busy}>
            {busy ? 'Reading PDF…' : 'Upload & Read'}
          </Button>
          <Button variant="secondary" onClick={() => nav('/')}>Cancel</Button>
        </div>
      </Card>
    </div>
  )
}
