{
  // Custom blue Mermaid theme (only the "base" theme is modifiable via themeVariables).
  // Tuned for readability on both the light and dark page backgrounds:
  // - blue edges / arrowheads (lineColor, arrowheadColor)
  // - dark node + edge-label text (nodeTextColor / textColor) -> WCAG AA
  // - light edge-label box (edgeLabelBackground)
  theme: 'base',
  themeVariables: {
    // edges / arrows (the "cross arrows")
    lineColor: '#2175b9',
    arrowheadColor: '#2175b9',
    // node text AND edge-label text (dark -> readable in dark mode)
    nodeTextColor: '#1f2933',
    textColor: '#172b4d',
    // box behind edge-label text
    edgeLabelBackground: '#ffffff',
    // node / card background and border
    mainBkg: '#ffffff',
    nodeBorder: '#2175b9',
    // derived/consistent accent colors
    primaryColor: '#e8f1fb',
    primaryBorderColor: '#2175b9',
    primaryTextColor: '#1f2933',
    clusterBkg: '#f4f8fd',
    clusterBorder: '#2175b9',
    titleColor: '#172b4d'
  }
}
