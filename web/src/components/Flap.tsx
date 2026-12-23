import { useEffect, useRef } from 'react'

interface Props {
  value: string | number
  /** Nombre minimal de cases (le texte est aligné à droite, cases vides à gauche). */
  cells?: number
  size?: 'sm' | 'md' | 'lg'
  className?: string
  label?: string
}

/**
 * Rangée de palettes : chaque caractère dans sa case. Quand la valeur change, seules les cases
 * modifiées basculent, l'une après l'autre (fondu simple si l'utilisateur réduit les animations).
 */
export function Flap({ value, cells = 0, size = 'md', className = '', label }: Props) {
  const text = String(value).toUpperCase().padStart(cells, ' ')
  const previous = useRef(text)
  const changed = previous.current !== text ? previous.current.padStart(text.length, ' ') : null
  // Mis à jour après l'affichage : un double rendu (mode strict) voit la même valeur précédente
  useEffect(() => { previous.current = text }, [text])

  return (
    <span className={`flap-row ${className}`} role="img" aria-label={label ?? String(value)}>
      {[...text].map((ch, i) => {
        const flips = changed !== null && changed[i] !== ch
        return (
          <span
            // La clé change avec le caractère pour relancer l'animation
            key={flips ? `${i}-${ch}-${text}` : `${i}-${ch}`}
            className={`flap flap-${size}${flips ? ' flip' : ''}${ch === ' ' ? ' blank' : ''}`}
            style={flips ? ({ '--delay': `${i * 45}ms` } as React.CSSProperties) : undefined}
            aria-hidden="true"
          >
            <span>{ch === ' ' ? '0' : ch}</span>
          </span>
        )
      })}
    </span>
  )
}
