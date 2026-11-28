import { ChangeEvent, DragEvent, useRef, useState } from 'react'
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
  const [dragging, setDragging] = useState(false)

  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    setFile(e.target.files?.[0] ?? null)
    setError('')
  }

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files?.[0]
    if (f) {
      setFile(f)
      setError('')
    }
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
          className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition ${
            dragging
              ? 'border-brand-500 bg-brand-50 scale-[1.01]'
              : 'border-slate-300 bg-slate-50/50 hover:border-brand-400 hover:bg-brand-50/40'
          }`}
          onClick={() => fileRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={onFile} />
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-brand-100 text-brand-600">
            <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5m-13.5-9L12 3m0 0 4.5 4.5M12 3v13.5" />
            </svg>
          </div>
          {file ? (
            <p className="text-sm font-semibold text-slate-800">
              {file.name}
              <span className="ml-2 font-normal text-slate-400">({(file.size / 1024).toFixed(0)} KB)</span>
            </p>
          ) : (
            <>
              <p className="text-sm font-semibold text-slate-700">Drop your PO PDF here</p>
              <p className="mt-1 text-xs text-slate-400">or click to browse · PDF only · max 5 MB</p>
            </>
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
