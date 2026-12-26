// Background thread of the front page. It holds all lines and draws them, so scrolling and clicking never wait for it.
import { Sheet } from './lib/paper.js';

let sheet;
self.onmessage = ({ data }) => {
  if (data.do === 'start') sheet = new Sheet(data.canvas, data.packed, data.days, data.open, (m) => self.postMessage(m));
  else if (data.do === 'size') sheet.size(data.width, data.most, data.dpr);
  else if (data.do === 'sample') sheet.sample(data.size);
  else if (data.do === 'thousand') sheet.thousand(data.size, data.times);
  else if (data.do === 'check') sheet.check(data.quick);
  else if (data.do === 'clear') sheet.clear();
};
