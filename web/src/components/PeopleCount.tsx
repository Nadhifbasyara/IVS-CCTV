import { describeCount, type Count } from '../live/count'

/** Angka besar untuk dilihat sekilas, kalimat lengkap untuk pembaca layar. */
export function PeopleCount({ count }: { count: Count | null }) {
  return (
    <span className="people">
      <span className="visually-hidden">{describeCount(count)}</span>
      <span aria-hidden>
        {count === null ? (
          'Tidak terhitung'
        ) : (
          <>
            <strong>{count.people}</strong> orang{count.sample && <small> (contoh)</small>}
          </>
        )}
      </span>
    </span>
  )
}
