import React from 'react'
import type { Register } from 'claude-code'

let totalTokens = 0

export const register: Register = (on, options) => {
  // Écouter les événements pour estimer ou récupérer les tokens utilisés
  on('tool.call', ($, e, next) => {
    // Incrémenter une estimation ou suivre l'utilisation si disponible
    totalTokens += 500 // estimation par défaut ou extraction si présent
    return next(e)
  })

  // Réinitialiser lors de la commande compact
  on('command.run', ($, e, next) => {
    if (e.command === 'compact' || e.text?.startsWith('/compact')) {
      totalTokens = 0
    }
    return next(e)
  })

  // Rendu de la barre au-dessus/en dessous de la saisie (AbovePrompt)
  on('ui.render', ($, e, next) => {
    if (e.component === 'AbovePrompt') {
      const { Box, Text } = $.ui.resolve(e)

      const maxTokens = 200000
      const percentage = Math.min(100, Math.max(0, (totalTokens / maxTokens) * 100))

      // Choix de la couleur selon le pourcentage
      let color = 'green'
      if (percentage <= 25) {
        color = 'darkgreen'
      } else if (percentage <= 45) {
        color = 'green'
      } else if (percentage <= 55) {
        color = 'yellow'
      } else if (percentage <= 80) {
        color = 'orange'
      } else {
        color = 'red'
      }

      // Dessiner une barre de progression simple (ex: [████░░░░░░] 45%)
      const barLength = 20
      const filledLength = Math.round((percentage / 100) * barLength)
      const bar = '█'.repeat(filledLength) + '░'.repeat(barLength - filledLength)

      return (
        <Box flexDirection="row" justifyContent="flex-end" paddingRight={2}>
          <Text color="gray">Tokens: </Text>
          <Text color={color}>[{bar}] {percentage.toFixed(1)}% ({totalTokens}/{maxTokens})</Text>
        </Box>
      )
    }
    return next(e)
  })
}
