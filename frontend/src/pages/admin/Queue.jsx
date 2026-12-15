import { useCallback, useEffect, useState } from 'react';
import { api, streamUrl } from '../../api.js';
import { Button, Msg, Tag, card } from '../../components/ui.jsx';
import { COLUMNS, PAYMENT_LABEL, PAYMENT_METHODS, rp } from '../../lib.js';

const merge = (list, o) => {
  const next = list.some((x) => x.id === o.id) ? list.map((x) => (x.id === o.id ? o : x)) : [...list, o];
  return next.sort((a, b) => new Date(a.createdAt) - new Date(b.createdAt));
};

/** Daftar pesanan hari ini + pembaruan real-time lewat Server-Sent Events. */
function useOrders(onExpired) {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [live, setLive] = useState(false);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    try {
      setOrders(await api.orders());
      setErr('');
    } catch (e) {
      if (e.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      else setErr(e.message);
    } finally {
      setLoading(false);
    }
  }, [onExpired]);

  useEffect(() => {
    load();
    let initialOpen = true;
    const es = new EventSource(streamUrl());
    es.onopen = () => {
      setLive(true);
      if (!initialOpen) load();
      initialOpen = false;
    };
    es.onerror = () => { setLive(false); if (es.readyState === 2) load(); };
    const onEvent = (ev) => setOrders((p) => merge(p, JSON.parse(ev.data)));
    es.addEventListener('created', onEvent);
    es.addEventListener('updated', onEvent);
    return () => es.close();
  }, [load]);

  return { orders, setOrders, loading, live, err, setErr, load };
}

export default function Queue({ onExpired }) {
  const { orders, setOrders, loading, live, err, setErr, load } = useOrders(onExpired);
  const [stepping, setStepping] = useState(null);
  const [verifying, setVerifying] = useState(null);
  const [confirmPay, setConfirmPay] = useState(null); // { order, method }
  const [notice, setNotice] = useState('');
  const [showCompleted, setShowCompleted] = useState(false);
  useEffect(() => {
  if (!notice) return;

  const timer = setTimeout(() => setNotice(''), 5000);
  return () => clearTimeout(timer);
}, [notice]);

  async function verifyPayment(o, method) {
    setVerifying(o.id);
    setErr('');
    setNotice('');
    try {
      const updated = await api.verifyPayment(o.id, method);
      setOrders((p) => merge(p, updated));
      setConfirmPay(null);
      setNotice(`Pembayaran ${updated.code} (${PAYMENT_LABEL[updated.paymentMethod] || method}) berhasil diverifikasi.`);
    } catch (e) {
      if (e.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      setErr(e.message);
      if (e.code === 'ALREADY_PAID') load();
    } finally {
      setVerifying(null);
    }
  }

  async function step(o, next) {
    setStepping(o.id);
    setErr('');
    setNotice('');
    try {
      const updated = await api.setStatus(o.id, next);
      setOrders((p) => merge(p, updated));
      setNotice(`Status ${updated.code} diperbarui menjadi "${updated.status}".`);
    } catch (e) {
      if (e.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      setErr(e.message);
      if (e.code === 'INVALID_TRANSITION' || e.code === 'PAYMENT_REQUIRED') load();
    } finally {
      setStepping(null);
    }
  }

  const unpaidCount = orders.filter((o) => o.paymentStatus !== 'paid').length;
  const completed = orders.filter((o) => o.status === 'selesai');
  const revenue = orders.filter((o) => o.paymentStatus === 'paid').reduce((a, o) => a + o.total, 0);
  const today = new Date().toLocaleDateString('id-ID', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Makassar',
  });

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display font-bold text-3xl sm:text-4xl">Antrean pesanan</h1>
          <p className="text-sm text-muted mt-1">{today} (WITA)</p>
        </div>
        <div className="flex items-center gap-2">
          <Tag ok={live}>{live ? 'Real-time aktif' : 'Menyambung ulang…'}</Tag>
          <Button variant="outline" size="sm" onClick={load}>Muat ulang</Button>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 my-4">
        {[
          [orders.length, 'pesanan hari ini'],
          [unpaidCount, 'menunggu verifikasi bayar'],
          [completed.length, 'pesanan selesai'],
          [rp(revenue), 'omzet terverifikasi'],
        ].map(([v, l]) => (
          <div key={l} className={`${card} px-4 py-3`}>
            <b className="font-display text-2xl block">{v}</b>
            <span className="text-xs text-muted">{l}</span>
          </div>
        ))}
      </div>

      {err && <Msg type="bad">{err}</Msg>}

      {loading ? (
        <p className="text-sm text-muted mt-4">Memuat antrean pesanan…</p>
      ) : (
        <div className="grid lg:grid-cols-3 gap-3.5 mt-4">
          {COLUMNS.map((c) => {
            const list = orders.filter((o) => o.status === c.status);
            return (
              <div key={c.status} className="bg-alt rounded-xl p-3">
                <h3 className="font-bold flex justify-between mb-2.5">
                  {c.label}
                  <span className="text-muted font-normal">{list.length}</span>
                </h3>
                {list.length === 0 && (
                  <div className="border border-dashed border-line rounded-lg p-3 text-sm text-muted">Belum ada pesanan.</div>
                )}
                {list.map((o) => {
                  const isPaid = o.paymentStatus === 'paid';
                  const isConfirming = confirmPay?.order.id === o.id;
                  return (
                    <div key={o.id} className={`${card} !rounded-[10px] p-3.5 mb-2.5`}>
                      <div className="flex justify-between text-xs text-muted">
                        <b className="text-ink text-sm">#{o.code}</b>
                        <span>
                          Meja {String(o.tableNo).padStart(2, '0')} ·{' '}
                          {new Date(o.createdAt).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Makassar' })}
                        </span>
                      </div>

                      <p className="my-2 text-sm leading-snug">
                        {o.items.map((i) => `${i.qty}× ${i.name}${i.sauce ? ` (${i.sauce})` : ''}`).join(', ')}
                        {o.note && <span className="block text-xs text-muted mt-1">Catatan: {o.note}</span>}
                      </p>

                      <div className="flex flex-wrap justify-between items-center gap-1.5 mb-2">
                        <b className="text-base">{rp(o.total)}</b>
                        <div className="flex flex-wrap gap-1">
                          <Tag>{PAYMENT_LABEL[o.paymentMethod] || 'Belum dicatat'}</Tag>
                          <Tag ok={isPaid}>{isPaid ? 'Lunas' : 'Belum bayar'}</Tag>
                        </div>
                      </div>

                      {isPaid && o.paidAt && (
                        <p className="text-[.72rem] text-muted mb-2.5">
                          Diverifikasi {o.verifiedBy ? `oleh ${o.verifiedBy}` : ''} ·{' '}
                          {new Date(o.paidAt).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Makassar' })}
                        </p>
                      )}

                      {/* Di kolom Baru, pembayaran wajib diverifikasi manual sebelum mulai produksi */}
                      {c.status === 'baru' && !isPaid ? (
                        <div className="grid gap-2">
                          {isConfirming ? (
                            <div className="p-2.5 rounded-lg bg-alt border border-line grid gap-2 text-xs">
                              <span className="font-bold">Konfirmasi pembayaran {o.code} ({rp(o.total)}):</span>
                              <div className="grid grid-cols-2 gap-1.5">
                                {PAYMENT_METHODS.map((pm) => (
                                  <button
                                    key={pm.value}
                                    type="button"
                                    onClick={() => setConfirmPay({ order: o, method: pm.value })}
                                    className={`px-2 py-2 rounded-lg border font-bold ${confirmPay.method === pm.value ? 'border-accent bg-accent/10 text-accent' : 'border-line bg-card'}`}
                                  >
                                    {PAYMENT_LABEL[pm.value]}
                                  </button>
                                ))}
                              </div>
                              <div className="flex gap-2">
                                <button
                                  type="button"
                                  disabled={verifying === o.id}
                                  onClick={() => verifyPayment(o, confirmPay.method)}
                                  className="flex-1 rounded-full py-2 font-bold bg-ok text-white disabled:opacity-60"
                                >
                                  {verifying === o.id ? 'Menyimpan…' : 'Ya, Sudah Bayar'}
                                </button>
                                <button
                                  type="button"
                                  disabled={verifying === o.id}
                                  onClick={() => setConfirmPay(null)}
                                  className="px-3 rounded-full py-2 border border-line bg-card font-medium"
                                >
                                  Batal
                                </button>
                              </div>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => setConfirmPay({ order: o, method: o.paymentMethod || 'cash' })}
                              className="w-full rounded-full py-2.5 font-bold bg-ok text-white min-h-[44px]"
                            >
                              Verifikasi Pembayaran
                            </button>
                          )}
                          <button
                            type="button"
                            disabled
                            title="Verifikasi pembayaran terlebih dahulu sebelum diproses"
                            className="w-full rounded-full py-2 text-xs font-bold bg-line text-muted cursor-not-allowed"
                          >
                            Mulai proses (Menunggu pembayaran)
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={stepping === o.id}
                          onClick={() => step(o, c.next)}
                          className={`w-full rounded-full py-2.5 font-bold min-h-[44px] disabled:opacity-60 ${c.btn}`}
                        >
                          {stepping === o.id ? 'Menyimpan…' : c.action}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      )}

      {/* Riwayat pesanan selesai hari ini */}
      {/* Riwayat pesanan selesai hari ini */}
<div className="mt-6">
  <div className="flex flex-wrap items-center justify-between gap-3">
    <button
      type="button"
      onClick={() => setShowCompleted((v) => !v)}
      className="text-sm font-bold text-accent underline"
    >
      {showCompleted ? 'Sembunyikan' : 'Lihat'} pesanan selesai hari ini ({completed.length})
    </button>

    {notice && (
      <p className="text-sm text-green-500 text-right">
        {notice}
      </p>
    )}
  </div>
        {showCompleted && (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 mt-3">
            {completed.length === 0 ? (
              <p className="text-sm text-muted">Belum ada pesanan yang selesai hari ini.</p>
            ) : completed.map((o) => (
              <div key={o.id} className={`${card} p-3 text-sm`}>
                <div className="flex justify-between font-bold">
                  <span>#{o.code} · Meja {o.tableNo}</span>
                  <span>{rp(o.total)}</span>
                </div>
                <p className="text-xs text-muted my-1">
                  {o.items.map((i) => `${i.qty}× ${i.name}`).join(', ')}
                </p>
                <div className="flex flex-wrap gap-1.5 text-xs text-muted">
                  <Tag ok={o.paymentStatus === 'paid'}>{PAYMENT_LABEL[o.paymentMethod] || 'Unknown'}</Tag>
                  {o.verifiedBy && <span>Verifikasi: {o.verifiedBy}</span>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
