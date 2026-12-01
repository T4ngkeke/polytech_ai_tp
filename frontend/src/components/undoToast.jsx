/**
 * undoToast.jsx — a toast with an Undo button, for 6 seconds (rule lists, archiving).
 */
import toast from 'react-hot-toast';
import { t as tr } from '../lib/i18n';

export default function undoToast(message, undo) {
  toast((tst) => (
    <span className="flex items-center gap-3">
      <span>{message}</span>
      {undo && (
        <button type="button" className="cursor-pointer font-semibold text-cream underline underline-offset-2"
          onClick={() => { toast.dismiss(tst.id); undo(); }}>
          {tr('t.undo')}
        </button>
      )}
    </span>
  ), { duration: 6000 });
}
