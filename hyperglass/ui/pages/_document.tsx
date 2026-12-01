import fs from 'node:fs';
import { ColorModeScript } from '@chakra-ui/react';
import Document, { Html, Head, Main, NextScript } from 'next/document';
import { CustomHtml, CustomJavascript, Favicon } from '~/elements';
import { googleFontUrl } from '~/util';
import favicons from '../favicon-formats';

import type { DocumentContext, DocumentInitialProps } from 'next/document';
import type { Config, Theme, ThemeConfig } from '~/types';

// Declare imported JSON type to avoid type errors when file is not present (testing).
const config = (await import('../hyperglass.json')) as unknown as Config;

interface DocumentExtra extends DocumentInitialProps, Pick<ThemeConfig, 'defaultColorMode'> {
  /** Stylesheet URL of each font. */
  fonts: Theme.Fonts;
  customJs: string;
  customHtml: string;
}

class MyDocument extends Document<DocumentExtra> {
  static async getInitialProps(ctx: DocumentContext): Promise<DocumentExtra> {
    const initialProps = await Document.getInitialProps(ctx);
    let customJs = '';
    let customHtml = '';

    if (fs.existsSync('custom.js')) {
      customJs = fs.readFileSync('custom.js').toString();
    }
    if (fs.existsSync('custom.html')) {
      customHtml = fs.readFileSync('custom.html').toString();
    }

    let fonts = { body: '', mono: '' };
    let defaultColorMode: 'light' | 'dark' | null = null;

    // const hyperglassUrl = process.env.HYPERGLASS_URL ?? '';
    // const {
    //   web: {
    //     theme: { fonts: themeFonts, defaultColorMode: themeDefaultColorMode },
    //   },
    // } = await getHyperglassConfig(hyperglassUrl);

    // The UI build writes each self-hosted font into public/fonts, so browsers do not
    // contact Google. Fonts that were not self-hosted fall back to Google Fonts.
    const fontUrl = (kind: 'body' | 'mono'): string =>
      fs.existsSync(`public/fonts/${kind}.css`)
        ? `/fonts/${kind}.css`
        : googleFontUrl(config.web.theme.fonts[kind]);
    fonts = { body: fontUrl('body'), mono: fontUrl('mono') };
    defaultColorMode = config.web.theme.defaultColorMode;

    return { customJs, customHtml, fonts, defaultColorMode, ...initialProps };
  }

  render(): JSX.Element {
    return (
      <Html lang="en">
        <Head>
          <meta name="language" content="en" />
          <meta httpEquiv="Content-Type" content="text/html" />
          <meta charSet="UTF-8" />
          {/* Before anything the page loads: browsers then send its address, which can
          hold a share ID (`/?share=<id>`), to this site only. Hyperglass also sends the
          header; this covers a UI served by something else. */}
          <meta name="referrer" content="same-origin" />
          <meta name="og:type" content="website" />
          <meta name="og:image" content="/images/opengraph.jpg" />
          <meta property="og:image:width" content="1200" />
          <meta property="og:image:height" content="630" />
          {Object.values(this.props.fonts).some(url => url.startsWith('https://')) && (
            <>
              <link rel="dns-prefetch" href="//fonts.gstatic.com" />
              <link rel="dns-prefetch" href="//fonts.googleapis.com" />
              <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
            </>
          )}
          <link href={this.props.fonts.mono} rel="stylesheet" />
          <link href={this.props.fonts.body} rel="stylesheet" />
          {favicons.map(favicon => (
            <Favicon key={JSON.stringify(favicon)} {...favicon} />
          ))}
          <CustomJavascript>{this.props.customJs}</CustomJavascript>
        </Head>
        <body>
          <ColorModeScript initialColorMode={this.props.defaultColorMode ?? 'system'} />
          <Main />
          <CustomHtml>{this.props.customHtml}</CustomHtml>
          <NextScript />
        </body>
      </Html>
    );
  }
}

export default MyDocument;
