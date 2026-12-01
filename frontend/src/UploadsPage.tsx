import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle, CheckCircle2, Clock3, CloudUpload, FileImage, FileVideo,
  Info, RefreshCw, Search, ShieldCheck, Upload, X,
} from 'lucide-react'
import { apiAssetUrl, getUploadAnalysis, getUploadDetails, getUploads, submitUpload, type UploadAnalysis, type UploadList, type UploadRecord } from './api'
import './uploads.css'

type Props = { onUploaded: () => void }

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(bytes >= 10 * 1024 * 1024 ? 0 : 1)} MB`
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function UploadsPage({ onUploaded }: Props) {
  const [data, setData] = useState<UploadList | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState('')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [validationError, setValidationError] = useState('')
  const [uploadError, setUploadError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [uploading, setUploading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [previewUrl, setPreviewUrl] = useState('')
  const [detail, setDetail] = useState<UploadRecord | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')
  const [analysis, setAnalysis] = useState<UploadAnalysis | null>(null)

  const allowedExtensions = data?.allowed_extensions ?? ['.jpg', '.jpeg', '.png', '.mp4']
  const maxSizeBytes = data?.max_size_bytes ?? 100 * 1024 * 1024

  const loadUploads = useCallback(async (signal?: AbortSignal, quiet = false) => {
    if (!quiet) setLoading(true)
    setListError('')
    try { setData(await getUploads(signal)) }
    catch (cause) {
      if (cause instanceof DOMException && cause.name === 'AbortError') return
      setListError(cause instanceof Error ? cause.message : 'Could not load uploaded files.')
    } finally { if (!signal?.aborted && !quiet) setLoading(false) }
  }, [])

  useEffect(() => {
    if (!data?.items.some(item => ['queued', 'processing'].includes(item.analysis_job?.status ?? ''))) return
    const timer = window.setInterval(() => { void loadUploads(undefined, true) }, 2500)
    return () => window.clearInterval(timer)
  }, [data, loadUploads])

  useEffect(() => {
    if (!detail || !analysis || !['queued', 'processing'].includes(analysis.job_status)) return
    const timer = window.setInterval(() => {
      void getUploadAnalysis(detail.file_id).then(setAnalysis).catch(() => undefined)
    }, 1500)
    return () => window.clearInterval(timer)
  }, [detail?.file_id, analysis?.job_status])

  useEffect(() => {
    const controller = new AbortController()
    void loadUploads(controller.signal)
    return () => controller.abort()
  }, [loadUploads])

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl('')
      return
    }
    const url = URL.createObjectURL(selectedFile)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [selectedFile])

  const validationMessage = useMemo(() => {
    if (!selectedFile) return ''
    const extension = `.${selectedFile.name.split('.').pop()?.toLowerCase() ?? ''}`
    if (!allowedExtensions.includes(extension)) return 'Choose a JPG, JPEG, PNG, or MP4 file.'
    if (!selectedFile.size) return 'This file is empty. Choose a file with content.'
    if (selectedFile.size > maxSizeBytes) return `This file is larger than the ${formatBytes(maxSizeBytes)} limit.`
    const expectedType = extension === '.png' ? 'image/png' : extension === '.mp4' ? 'video/mp4' : 'image/jpeg'
    if (selectedFile.type && selectedFile.type !== expectedType) return 'The file type does not match its extension.'
    return ''
  }, [allowedExtensions, maxSizeBytes, selectedFile])

  function chooseFile(file?: File) {
    setSuccessMessage('')
    setUploadError('')
    setSelectedFile(file ?? null)
    setValidationError('')
  }

  function acceptDrop(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setDragging(false)
    chooseFile(event.dataTransfer.files[0])
  }

  async function uploadSelectedFile() {
    if (!selectedFile || validationMessage) {
      setValidationError(validationMessage || 'Choose a file before uploading.')
      return
    }
    setUploading(true)
    setUploadError('')
    setSuccessMessage('')
    try {
      const uploaded = await submitUpload(selectedFile)
      setSelectedFile(null)
      setValidationError('')
      setSuccessMessage(`${uploaded.filename} was saved. Object detection has been queued.`)
      await loadUploads()
      onUploaded()
    } catch (cause) {
      setUploadError(cause instanceof Error ? cause.message : 'The file could not be uploaded.')
    } finally { setUploading(false) }
  }

  async function inspectUpload(upload: UploadRecord) {
    setDetail(upload)
    setAnalysis(null)
    setDetailError('')
    setDetailLoading(true)
    try {
      const [record, result] = await Promise.all([getUploadDetails(upload.file_id), getUploadAnalysis(upload.file_id)])
      setDetail(record)
      setAnalysis(result)
    }
    catch (cause) { setDetailError(cause instanceof Error ? cause.message : 'Could not load file details.') }
    finally { setDetailLoading(false) }
  }

  const isVideo = selectedFile?.type === 'video/mp4' || selectedFile?.name.toLowerCase().endsWith('.mp4')

  return <>
    <div className="page-heading upload-heading"><div><div className="eyebrow"><span className="eyebrow-line"></span> DATA INTAKE</div><h1>Upload &amp; datasets</h1><p className="page-subtitle">Add aerial imagery and video for object detection and evidence review.</p></div><button className="secondary-button" onClick={() => void loadUploads()} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''}/> Refresh list</button></div>

    <div className="upload-notice"><Info size={17}/><p><strong>Detection scope:</strong> YOLO26n uses local weights when available and detects common COCO objects. It does not detect floodwater or determine building damage. Every result needs human review.</p></div>

    <div className="upload-layout">
      <section className="panel upload-panel" aria-labelledby="upload-form-title">
        <div className="panel-header"><div><div className="section-kicker">NEW DATASET</div><h2 id="upload-form-title">Add a file</h2></div><ShieldCheck size={17} className="upload-panel-icon"/></div>
        <label className={`dropzone ${dragging ? 'dropzone-active' : ''} ${selectedFile && !validationMessage ? 'dropzone-selected' : ''}`} htmlFor="dataset-file" onDragOver={event => { event.preventDefault(); setDragging(true) }} onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget as Node)) setDragging(false) }} onDrop={acceptDrop}>
          <input id="dataset-file" type="file" accept={allowedExtensions.join(',')} onChange={event => { chooseFile(event.currentTarget.files?.[0]); event.currentTarget.value = '' }} />
          <span className="dropzone-icon"><CloudUpload size={22}/></span>
          <strong>{dragging ? 'Drop the file to add it' : 'Drag a file here or browse'}</strong>
          <span>JPG, JPEG, PNG or MP4 ? up to {formatBytes(maxSizeBytes)}</span>
        </label>

        {selectedFile && <div className="preview-card">
          <div className="preview-head"><div><span className="section-kicker">LOCAL PREVIEW</span><strong title={selectedFile.name}>{selectedFile.name}</strong><span>{formatBytes(selectedFile.size)} <b>?</b> {isVideo ? 'MP4 video' : selectedFile.type || 'Image file'}</span></div><button className="icon-button remove-file" aria-label="Remove selected file" onClick={() => chooseFile()}><X size={17}/></button></div>
          <div className="preview-frame">{previewUrl && (isVideo ? <video src={previewUrl} controls preload="metadata" aria-label={`Preview of ${selectedFile.name}`} /> : <img src={previewUrl} alt={`Preview of ${selectedFile.name}`} />)}</div>
        </div>}

        {(validationMessage || validationError) && <div className="upload-inline-error" role="alert"><AlertCircle size={15}/><span>{validationMessage || validationError}</span></div>}
        {uploadError && <div className="upload-error" role="alert"><AlertCircle size={16}/><div><strong>Upload failed</strong><span>{uploadError}</span></div></div>}
        {successMessage && <div className="upload-success" role="status"><CheckCircle2 size={16}/><span>{successMessage}</span></div>}

        <div className="upload-actions"><span>Files stay outside the public frontend folder.</span><button className="primary-button" onClick={() => void uploadSelectedFile()} disabled={!selectedFile || Boolean(validationMessage) || uploading}><Upload size={15}/>{uploading ? 'Uploading?' : 'Upload file'}</button></div>
      </section>

      <aside className="panel upload-guidance"><div className="section-kicker">FILE REQUIREMENTS</div><h2>Supported evidence</h2><div className="format-list"><div><span className="format-icon image"><FileImage size={16}/></span><span><strong>Images</strong><small>JPG, JPEG and PNG</small></span></div><div><span className="format-icon video"><FileVideo size={16}/></span><span><strong>Video</strong><small>MP4 clips</small></span></div></div><div className="guidance-rule"></div><p>File type and size are checked in your browser and again by the API. The original name is kept as metadata; storage uses a unique identifier.</p><p>Location is recorded as unavailable until a verified source is provided. Uploading does not add coordinates.</p></aside>
    </div>

    <section className="panel dataset-panel" aria-labelledby="dataset-table-title">
      <div className="panel-header dataset-header"><div><div className="section-kicker">SAVED FILES</div><h2 id="dataset-table-title">Datasets <span className="dataset-count">{data ? data.total.toLocaleString() : '?'}</span></h2></div><span className="dataset-header-note">Latest uploads first</span></div>
      {listError && <div className="upload-list-error" role="alert"><AlertCircle size={16}/><span>{listError}</span><button className="secondary-button" onClick={() => void loadUploads()}>Try again</button></div>}
      {loading ? <div className="dataset-state"><RefreshCw size={18} className="spin"/><strong>Loading saved files?</strong><span>Retrieving records from the database.</span></div>
        : !listError && data?.items.length === 0 ? <div className="dataset-state"><span className="dataset-empty-icon"><Search size={19}/></span><strong>No datasets yet</strong><span>Uploaded files will appear here after they are saved.</span></div>
          : !listError && data && <div className="dataset-table-wrap"><table className="dataset-table"><thead><tr><th>File</th><th>Type</th><th>Size</th><th>Uploaded</th><th>Processing</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{data.items.map(item => <tr key={item.file_id}><td><div className="dataset-file"><span className="dataset-file-icon">{item.media_type === 'video/mp4' ? <FileVideo size={16}/> : <FileImage size={16}/>}</span><span><strong title={item.filename}>{item.filename}</strong><small>{item.file_id.slice(0, 8)}?</small></span></div></td><td>{item.media_type === 'video/mp4' ? 'MP4 video' : item.media_type === 'image/png' ? 'PNG image' : 'JPEG image'}</td><td>{formatBytes(item.size_bytes)}</td><td>{formatTime(item.uploaded_at)}</td><td><span className={`processing-badge ${item.analysis_job?.status === 'queued' || item.analysis_job?.status === 'processing' ? 'queued' : ''}`}><span></span>{item.analysis_job ? `${item.analysis_job.status.replaceAll('_', ' ')}${item.analysis_job.status === 'processing' ? ` ? ${item.analysis_job.progress}%` : ''}` : 'No job'}</span></td><td><button className="table-action" onClick={() => void inspectUpload(item)}>Details</button></td></tr>)}</tbody></table></div>}
      <div className="dataset-footer">{data?.items.length ? <><Clock3 size={13}/> Job status refreshes automatically while detection is queued or running.</> : <><ShieldCheck size={13}/> Dataset records are returned from the project database. No demonstration files are included.</>}</div>
    </section>

    {detail && <div className="detail-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) setDetail(null) }}><section className="detail-dialog" role="dialog" aria-modal="true" aria-labelledby="detail-title"><div className="detail-heading"><div><div className="section-kicker">DATASET RECORD</div><h2 id="detail-title">File details</h2></div><button className="icon-button" onClick={() => setDetail(null)} aria-label="Close file details"><X size={18}/></button></div>{detailLoading ? <div className="detail-loading"><RefreshCw size={18} className="spin"/>Loading current record?</div> : detailError ? <div className="upload-inline-error" role="alert"><AlertCircle size={15}/>{detailError}</div> : <><dl className="detail-list"><div><dt>File name</dt><dd>{detail.filename}</dd></div><div><dt>Unique file ID</dt><dd className="detail-id">{detail.file_id}</dd></div><div><dt>Media type</dt><dd>{detail.media_type}</dd></div><div><dt>File size</dt><dd>{formatBytes(detail.size_bytes)}</dd></div><div><dt>Upload status</dt><dd>{detail.status}</dd></div><div><dt>Uploaded</dt><dd>{formatTime(detail.uploaded_at)}</dd></div><div><dt>Analysis job</dt><dd>{detail.analysis_job ? `#${detail.analysis_job.id} ? ${analysis?.job_status ?? detail.analysis_job.status}${analysis?.job_status === 'processing' ? ` ? ${analysis.progress}%` : ''}` : 'Not available for this record'}</dd></div><div><dt>Dimensions</dt><dd>{analysis?.media_width && analysis.media_height ? `${analysis.media_width} ? ${analysis.media_height}` : 'Unavailable'}</dd></div><div><dt>Duration / codec</dt><dd>{analysis?.media_duration_seconds ? `${analysis.media_duration_seconds}s ? ${analysis.video_codec ?? 'codec unknown'}` : 'Not applicable'}</dd></div><div><dt>Location</dt><dd>Unavailable ? no coordinates recorded</dd></div></dl>
      {analysis?.job_status === 'failed' && <div className="upload-inline-error" role="alert"><AlertCircle size={15}/><span>{analysis.error_message || 'Detection failed. See backend logs for details.'}</span></div>}
      {analysis?.job_status === 'processing' && <div className="detail-note"><RefreshCw size={15} className="spin"/><span>Object detection is running: {analysis.progress}% complete.</span></div>}
      {analysis?.job_status === 'queued' && <div className="detail-note"><Clock3 size={15}/><span>Saved and waiting for the inference worker.</span></div>}
      {analysis?.model_scope && <div className="detail-note"><Info size={15}/><span>{analysis.model_scope}</span></div>}
      {analysis?.annotated_url && <div className="result-preview"><h3>Annotated output</h3><img src={apiAssetUrl(analysis.annotated_url)} alt="Image with model detection boxes" /></div>}
      {analysis?.job_status === 'completed' && <div className="result-section"><h3>Detections ({analysis.detections.length})</h3>{analysis.detections.length ? <ul>{analysis.detections.map(item => <li key={item.id}><strong>{item.class_name}</strong><span>{(item.confidence * 100).toFixed(1)}% confidence ? box {item.bbox.map(value => Math.round(value)).join(', ')}{item.frame_time_seconds !== null ? ` ? ${item.frame_time_seconds.toFixed(1)}s` : ''}</span></li>)}</ul> : <p>No objects were detected at the configured threshold. This does not indicate that the scene is safe or undamaged.</p>}</div>}
    </>}</section></div>}
  </>
}

export default UploadsPage
