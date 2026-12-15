import { useEffect, useState } from 'react';
import { api } from '../../api.js';
import { useApp } from '../../AppContext.jsx';
import { Button, MenuState, Msg, Tag, card, inputCls } from '../../components/ui.jsx';
import { rp } from '../../lib.js';

const EMPTY_FORM = {
  name: '', price: '', category: '', description: '', hasSauce: false, available: true,
};

function validateForm(f) {
  const name = f.name.trim();
  const category = f.category.trim();
  const description = f.description.trim();
  const price = Number(f.price);
  if (name.length < 2 || name.length > 80) return 'Nama menu harus 2–80 karakter.';
  if (f.price === '' || !Number.isInteger(price) || price < 0 || price > 1000000) {
    return 'Harga harus berupa bilangan bulat antara 0 dan Rp1.000.000.';
  }
  if (!category || category.length > 40) return 'Kategori wajib diisi (maksimal 40 karakter).';
  if (description.length > 120) return 'Deskripsi maksimal 120 karakter.';
  return '';
}

export default function MenuManager({ onExpired }) {
  const { menu, setMenu, menuErr, loadMenu } = useApp();
  const [err, setErr] = useState('');
  const [notice, setNotice] = useState('');
  const [togglingId, setTogglingId] = useState(null);

  useEffect(() => {
  if (!notice) return;

  const timer = setTimeout(() => {
    setNotice('');
  }, 5000);

  return () => clearTimeout(timer);
}, [notice]);

  const [activeCat, setActiveCat] = useState('Semua');
  const [search, setSearch] = useState('');

  // Modal Tambah / Edit Menu
  const [modalMode, setModalMode] = useState(null); // null | 'create' | 'edit'
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formErr, setFormErr] = useState('');
  const [saving, setSaving] = useState(false);

  // Modal Konfirmasi Hapus
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const categories = menu ? [...new Set(menu.map((m) => m.category))] : [];
  const q = search.trim().toLowerCase();

  function openCreate() {
    setForm({ ...EMPTY_FORM, category: categories[0] || '' });
    setEditingId(null);
    setFormErr('');
    setModalMode('create');
  }

  function openEdit(m) {
    setForm({
      name: m.name,
      price: String(m.price),
      category: m.category,
      description: m.description || '',
      hasSauce: Boolean(m.hasSauce),
      available: Boolean(m.available),
    });
    setEditingId(m.id);
    setFormErr('');
    setModalMode('edit');
  }

  async function submitForm(e) {
    e.preventDefault();
    const validationError = validateForm(form);
    if (validationError) { setFormErr(validationError); return; }

    const payload = {
      name: form.name.trim(),
      price: Number(form.price),
      category: form.category.trim(),
      description: form.description.trim(),
      hasSauce: Boolean(form.hasSauce),
      available: Boolean(form.available),
    };

    setSaving(true);
    setFormErr('');
    setErr('');
    setNotice('');
    try {
      if (modalMode === 'create') {
        const created = await api.createMenu(payload);
        setMenu((list) => [...(list || []), created].sort((a, b) => a.category.localeCompare(b.category) || a.id - b.id));
        setNotice(`Menu "${created.name}" berhasil ditambahkan.`);
      } else {
        const updated = await api.updateMenu(editingId, payload);
        setMenu((list) => list.map((x) => (x.id === editingId ? updated : x)));
        setNotice(`Menu "${updated.name}" berhasil diperbarui.`);
      }
      setModalMode(null);
    } catch (ex) {
      if (ex.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      setFormErr(ex.message);
    } finally {
      setSaving(false);
    }
  }

  async function toggle(m) {
    setTogglingId(m.id);
    setErr('');
    setNotice('');
    try {
      const updated = await api.setAvailable(m.id, !m.available);
      setMenu((list) => list.map((x) => (x.id === m.id ? updated : x)));
      setNotice(`"${updated.name}" ditandai ${updated.available ? 'tersedia' : 'habis'}.`);
    } catch (e) {
      if (e.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      setErr(e.message);
    } finally {
      setTogglingId(null);
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    setErr('');
    setNotice('');
    try {
      await api.deleteMenu(deleteTarget.id);
      setMenu((list) => list.filter((x) => x.id !== deleteTarget.id));
      setNotice(`Menu "${deleteTarget.name}" telah dihapus dari daftar menu.`);
      setDeleteTarget(null);
    } catch (e) {
      if (e.status === 401) onExpired('Sesi berakhir. Silakan login lagi.');
      setErr(e.message);
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  }

  const visibleCategories = categories.filter((c) => activeCat === 'Semua' || c === activeCat);
  const itemsFor = (cat) => menu.filter((m) => m.category === cat
    && (!q || m.name.toLowerCase().includes(q) || m.description.toLowerCase().includes(q)));

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display font-bold text-3xl sm:text-4xl">Kelola menu</h1>
          <p className="text-sm text-muted mt-1">Tambah, ubah detail menu, atau tandai menu habis agar tidak dipesan pelanggan.</p>
        </div>
        <Button variant="primary" onClick={openCreate}>+ Tambah Menu</Button>
      </div>

      {err && <Msg type="bad">{err}</Msg>}

      {menu && (
        <div className="flex flex-wrap items-center gap-2 my-4">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Cari nama atau deskripsi menu…"
            aria-label="Cari menu"
            className={`${inputCls} sm:max-w-[260px]`}
          />
          <div className="flex flex-wrap gap-1.5">
            {['Semua', ...categories].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCat(cat)}
                className={`px-3 py-1.5 rounded-full text-xs font-bold border ${activeCat === cat ? 'bg-ink text-on-ink border-ink' : 'bg-card border-line text-ink'}`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
      )}

      {!menu ? <MenuState err={menuErr} onRetry={loadMenu} /> : (() => {
        const sections = visibleCategories.map((c) => ({ c, items: itemsFor(c) })).filter((s) => s.items.length > 0);
        if (sections.length === 0) {
          return <div className={`${card} p-5 text-sm text-muted`}>Tidak ada menu yang sesuai filter.</div>;
        }
        return sections.map(({ c, items }, sectionIndex) => (
          <div key={c} className="mb-5">
            <div className="relative flex items-center justify-between mb-2 min-h-8">
  <h2 className="font-display font-bold text-lg">
    {c} <span className="text-sm font-normal text-muted">({items.length})</span>
  </h2>

  {sectionIndex === 0 && notice && (
  <div className="absolute right-0 top-1 z-10 max-w-[65%] text-right text-xs font-medium text-green-400">
    {notice}
  </div>
)}
</div>
            {items.map((m) => (
              <div key={m.id} className={`${card} flex flex-wrap items-center gap-3 px-3.5 py-3 mb-2`}>
                <div className="flex-1 min-w-[180px]">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <b>{m.name}</b>
                    {m.hasSauce && <Tag>Pilih saus</Tag>}
                    <Tag ok={m.available}>{m.available ? 'Tersedia' : 'Habis'}</Tag>
                  </div>
                  <small className="text-muted block mt-0.5">
                    <b className="text-accent">{rp(m.price)}</b>
                    {m.description ? ` · ${m.description}` : ''}
                  </small>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Button variant="outline" size="sm" disabled={togglingId === m.id} onClick={() => toggle(m)}>
                    {togglingId === m.id ? 'Menyimpan…' : m.available ? 'Tandai habis' : 'Tersedia lagi'}
                  </Button>
                  <Button variant="dark" size="sm" onClick={() => openEdit(m)}>Edit</Button>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(m)}
                    className="px-3 py-1.5 rounded-full text-xs font-bold border border-bad text-bad hover:bg-bad/10"
                  >
                    Hapus
                  </button>
                </div>
              </div>
            ))}
          </div>
        ));
      })()}

      {/* Modal Tambah / Edit Menu */}
      {modalMode && (
        <div role="dialog" aria-modal="true" aria-labelledby="menu-modal-title"
          className="fixed inset-0 z-30 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={submitForm} className={`${card} w-full max-w-[460px] p-5 grid gap-3 max-h-[90vh] overflow-auto`}>
            <div className="flex justify-between items-center">
              <h2 id="menu-modal-title" className="font-display font-bold text-2xl">
                {modalMode === 'create' ? 'Tambah menu baru' : 'Edit menu'}
              </h2>
              <button type="button" onClick={() => setModalMode(null)} className="text-sm text-muted px-2 py-1">Tutup</button>
            </div>

            <div>
              <label htmlFor="m-name" className="text-sm font-medium block mb-1">Nama menu *</label>
              <input id="m-name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}
                maxLength={80} required placeholder="Contoh: Chicken Katsu + Nasi" className={inputCls} />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="m-price" className="text-sm font-medium block mb-1">Harga (Rp) *</label>
                <input id="m-price" type="number" min={0} max={1000000} step={500} value={form.price}
                  onChange={(e) => setForm({ ...form, price: e.target.value })} required placeholder="15000" className={inputCls} />
              </div>
              <div>
                <label htmlFor="m-cat" className="text-sm font-medium block mb-1">Kategori *</label>
                <input id="m-cat" list="menu-cats" value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })} maxLength={40} required
                  placeholder="Contoh: Nasi Goreng" className={inputCls} />
                <datalist id="menu-cats">
                  {categories.map((c) => <option key={c} value={c} />)}
                </datalist>
              </div>
            </div>

            <div>
              <label htmlFor="m-desc" className="text-sm font-medium block mb-1">Deskripsi (opsional)</label>
              <textarea id="m-desc" rows={2} maxLength={120} value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Keterangan singkat menu (maks 120 karakter)" className={inputCls} />
            </div>

            <div className="flex flex-wrap gap-4 py-1 text-sm">
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.hasSauce} onChange={(e) => setForm({ ...form, hasSauce: e.target.checked })} />
                <span>Wajib pilih saus</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.available} onChange={(e) => setForm({ ...form, available: e.target.checked })} />
                <span>Tersedia untuk dipesan</span>
              </label>
            </div>

            {formErr && <Msg type="bad">{formErr}</Msg>}

            <div className="flex justify-end gap-2 mt-1">
              <Button type="button" variant="outline" size="sm" onClick={() => setModalMode(null)}>Batal</Button>
              <Button type="submit" variant="primary" size="sm" disabled={saving}>
                {saving ? 'Menyimpan…' : modalMode === 'create' ? 'Simpan menu' : 'Simpan perubahan'}
              </Button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Konfirmasi Hapus Menu */}
      {deleteTarget && (
        <div role="dialog" aria-modal="true" aria-labelledby="del-modal-title"
          className="fixed inset-0 z-30 bg-black/50 flex items-center justify-center p-4">
          <div className={`${card} w-full max-w-[420px] p-5 grid gap-3`}>
            <h2 id="del-modal-title" className="font-display font-bold text-xl">Hapus menu "{deleteTarget.name}"?</h2>
            <p className="text-sm text-muted">
              Jika menu hanya sementara kosong, sebaiknya pilih <b>Tandai Habis</b> agar tidak hilang dari daftar.
              Menghapus menu akan menghapusnya secara permanen, namun catatan nama dan harga pada histori transaksi lama tetap terjaga.
            </p>
            <div className="flex flex-wrap justify-end gap-2 mt-1">
              <Button type="button" variant="outline" size="sm" disabled={deleting} onClick={() => setDeleteTarget(null)}>Batal</Button>
              {deleteTarget.available && (
                <Button type="button" variant="dark" size="sm" disabled={deleting} onClick={async () => {
                  const target = deleteTarget;
                  setDeleteTarget(null);
                  await toggle(target);
                }}>
                  Tandai Habis Saja
                </Button>
              )}
              <button
                type="button"
                disabled={deleting}
                onClick={confirmDelete}
                className="rounded-full px-4 py-1.5 text-sm font-bold bg-bad text-white disabled:opacity-60"
              >
                {deleting ? 'Menghapus…' : 'Ya, Hapus Permanen'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
