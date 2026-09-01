{
  // Initial theme, kept in sync with the page theme (see head_custom.html):
  // localStorage 'theme' === 'light' -> light mermaid theme ('default')
  // otherwise (null or 'dark')       -> mermaid 'dark'
  theme: localStorage.getItem('theme') === 'light' ? 'default' : 'dark'
}
