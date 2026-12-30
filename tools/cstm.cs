// The music format of the game (BCSTM with DSP-ADPCM sound: 4 bits per sample).
//
//   cstm enc TEMPLATE.bcstm IN.wav OUT.bcstm LOOPSTART    WAV (16 bit, stereo) -> music file. The header comes from a file of the game.
//                                                         LOOPSTART in samples, a multiple of 14336, or -1; the loop ends at the end
//   cstm dec IN.bcstm OUT.wav [LOOPS]                     music file -> WAV, the loop is played LOOPS times (default 1)
//                                                         the exit code is the number of wrong entries in the file (0 = clean)
//
// Written for the C# compiler that is part of Windows (C# 5).
using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;

static class Cstm
{
    const int BlockBytes = 0x2000, BlockSamples = 14336; // one block of one channel; a frame is 8 bytes for 14 samples

    static int Main(string[] args)
    {
        return args[0] == "dec" ? DecodeFile(args) : EncodeFile(args);
    }

    // ---------- numbers and WAV files
    static ushort U16(byte[] d, int at) { return BitConverter.ToUInt16(d, at); }
    static short S16(byte[] d, int at) { return BitConverter.ToInt16(d, at); }
    static int I32(byte[] d, int at) { return BitConverter.ToInt32(d, at); }

    static void Put16(byte[] d, int at, int v)
    {
        d[at] = (byte)v;
        d[at + 1] = (byte)(v >> 8);
    }

    static void Put32(byte[] d, int at, int v)
    {
        Put16(d, at, v);
        Put16(d, at + 2, v >> 16);
    }

    static void PutText(byte[] d, int at, string s) { Encoding.ASCII.GetBytes(s).CopyTo(d, at); }

    static short Clip(int v) { return (short)(v > 32767 ? 32767 : v < -32768 ? -32768 : v); }

    static short[][] LoadWav(string path, out int rate)
    {
        byte[] d = File.ReadAllBytes(path);
        int p = 12, channels = 0, bits = 0, data = 0, length = 0;
        rate = 0;
        while (p + 8 <= d.Length)
        {
            string id = Encoding.ASCII.GetString(d, p, 4);
            int n = I32(d, p + 4);
            if (id == "fmt ")
            {
                channels = U16(d, p + 10);
                rate = I32(d, p + 12);
                bits = U16(d, p + 22);
            }
            if (id == "data")
            {
                data = p + 8;
                length = Math.Min(n < 0 ? int.MaxValue : n, d.Length - data);
                break;
            }
            p += 8 + n + (n & 1);
        }
        if (bits != 16) throw new Exception("the WAV file must have 16 bits");
        int count = length / 2 / channels;
        var sound = new short[channels][];
        for (int c = 0; c < channels; c++)
        {
            sound[c] = new short[count];
            for (int i = 0; i < count; i++) sound[c][i] = S16(d, data + 2 * (i * channels + c));
        }
        return sound;
    }

    static void SaveWav(string path, short[][] sound, int rate, int count)
    {
        int channels = sound.Length;
        var o = new byte[44 + 2 * channels * count];
        PutText(o, 0, "RIFF");
        Put32(o, 4, o.Length - 8);
        PutText(o, 8, "WAVEfmt ");
        Put32(o, 16, 16);
        Put16(o, 20, 1);
        Put16(o, 22, channels);
        Put32(o, 24, rate);
        Put32(o, 28, rate * 2 * channels);
        Put16(o, 32, 2 * channels);
        Put16(o, 34, 16);
        PutText(o, 36, "data");
        Put32(o, 40, 2 * channels * count);
        for (int i = 0; i < count; i++)
            for (int c = 0; c < channels; c++) Put16(o, 44 + 2 * (i * channels + c), sound[c][i]);
        File.WriteAllBytes(path, o);
    }

    // ---------- the sound itself: every sample is predicted from the two before it, and only the difference is stored

    // Eight pairs of prediction factors per channel: all frames are sorted into eight groups by the pair that suits them best
    static short[] Coefficients(short[] x)
    {
        int frames = Math.Max(1, x.Length / 14);
        double[] c0 = new double[frames], r1 = new double[frames], r2 = new double[frames];
        double[] a = new double[frames], b = new double[frames], c = new double[frames];
        double[] weight = new double[frames], bestP = new double[frames], bestQ = new double[frames];
        for (int f = 0; f < frames; f++)
        {
            double C0 = 0, R1 = 0, R2 = 0, A = 0, B = 0, C = 0;
            for (int i = 0; i < 14 && f * 14 + i < x.Length; i++)
            {
                int t = f * 14 + i;
                double y = x[t], u = t > 0 ? x[t - 1] : 0, v = t > 1 ? x[t - 2] : 0;
                C0 += y * y;
                R1 += y * u;
                R2 += y * v;
                A += u * u;
                B += u * v;
                C += v * v;
            }
            c0[f] = C0; r1[f] = R1; r2[f] = R2; a[f] = A; b[f] = B; c[f] = C;
            double det = A * C - B * B, p, q;
            if (det > 1e-6 * A * C + 1)
            {
                p = (R1 * C - R2 * B) / det;
                q = (R2 * A - R1 * B) / det;
            }
            else
            {
                p = A > 0 ? R1 / A : 0;
                q = 0;
            }
            bestP[f] = p;
            bestQ[f] = q;
            double error = C0 - 2 * (p * R1 + q * R2) + p * p * A + 2 * p * q * B + q * q * C;
            weight[f] = C0 < 200 ? 0 : 1 / (Math.Max(error, 0) + C0 * 1e-4 + 30);
        }

        double[] P = { 0, 1.0, 1.6, 1.8, 1.9, 0.5, 1.3, 1.95 }, Q = { 0, 0, -0.7, -0.85, -0.95, 0.1, -0.4, -0.97 };
        for (int round = 0; round < 24; round++)
        {
            double[] sa = new double[8], sb = new double[8], sc = new double[8], s1 = new double[8], s2 = new double[8];
            var members = new int[8];
            for (int f = 0; f < frames; f++)
            {
                if (weight[f] == 0) continue;
                double least = double.MaxValue;
                int best = 0;
                for (int k = 0; k < 8; k++)
                {
                    double e = c0[f] - 2 * (P[k] * r1[f] + Q[k] * r2[f]) + P[k] * P[k] * a[f] + 2 * P[k] * Q[k] * b[f] + Q[k] * Q[k] * c[f];
                    if (e < least) { least = e; best = k; }
                }
                members[best]++;
                double g = weight[f];
                sa[best] += g * a[f];
                sb[best] += g * b[f];
                sc[best] += g * c[f];
                s1[best] += g * r1[f];
                s2[best] += g * r2[f];
            }
            for (int k = 0; k < 8; k++)
            {
                if (members[k] < 4) // an almost empty group starts again with the factors of some other frame
                {
                    int f = Math.Abs((int)((long)(round * 7919 + k * 104729) * 31 % frames));
                    P[k] = Math.Max(-2, Math.Min(2, bestP[f]));
                    Q[k] = Math.Max(-1, Math.Min(1, bestQ[f]));
                    continue;
                }
                double det = sa[k] * sc[k] - sb[k] * sb[k];
                if (det > 1e-9 * sa[k] * sc[k])
                {
                    P[k] = (s1[k] * sc[k] - s2[k] * sb[k]) / det;
                    Q[k] = (s2[k] * sa[k] - s1[k] * sb[k]) / det;
                }
            }
        }
        var o = new short[16];
        for (int k = 0; k < 8; k++)
        {
            o[2 * k] = Clip((int)Math.Round(P[k] * 2048));
            o[2 * k + 1] = Clip((int)Math.Round(Q[k] * 2048));
        }
        return o;
    }

    // One frame with the best pair and the best scale. h1 and h2 are the last two samples as the game will hear them
    static void EncodeFrame(short[] x, int at, int n, short[] factors, ref int h1, ref int h2, byte[] o, int to)
    {
        double least = double.MaxValue;
        int next1 = 0, next2 = 0, pair = 0, scale = 0;
        int[] steps = new int[14], best = new int[14];
        for (int k = 0; k < 8; k++)
        {
            int c1 = factors[2 * k], c2 = factors[2 * k + 1], p1 = h1, p2 = h2, largest = 0;
            for (int i = 0; i < n; i++)
            {
                int s = x[at + i];
                largest = Math.Max(largest, Math.Abs(s - ((c1 * p1 + c2 * p2 + 1024) >> 11)));
                p2 = p1;
                p1 = s;
            }
            int first = 0;
            while (first < 12 && (largest >> first) > 7) first++;
            if (first > 0) first--;
            for (int tries = 0; tries < 3 && first <= 12; tries++, first++)
            {
                double error = 0;
                int a1 = h1, a2 = h2, step = 1 << first;
                bool over = false;
                for (int i = 0; i < n; i++)
                {
                    int guess = c1 * a1 + c2 * a2;
                    int z = (int)Math.Round(((x[at + i] << 11) - guess) / (2048.0 * step));
                    if (z > 7) { over |= z > 8; z = 7; }
                    if (z < -8) { over |= z < -9; z = -8; }
                    int y = Clip((((z * step) << 11) + 1024 + guess) >> 11);
                    double e = x[at + i] - y;
                    error += e * e;
                    if (error >= least) break;
                    steps[i] = z;
                    a2 = a1;
                    a1 = y;
                }
                if (error < least)
                {
                    least = error;
                    pair = k;
                    scale = first;
                    next1 = a1;
                    next2 = a2;
                    Array.Copy(steps, best, 14);
                }
                if (!over && tries >= 1) break;
            }
        }
        o[to] = (byte)(pair << 4 | scale);
        for (int i = 0; i < 14; i += 2)
        {
            int high = i < n ? best[i] & 15 : 0, low = i + 1 < n ? best[i + 1] & 15 : 0;
            if (to + 1 + i / 2 < o.Length) o[to + 1 + i / 2] = (byte)(high << 4 | low);
        }
        h1 = next1;
        h2 = next2;
    }

    static void Decode(byte[] d, int from, int n, short[] factors, ref int h1, ref int h2, short[] y, int at)
    {
        int head = 0;
        for (int i = 0; i < n; i++)
        {
            int frame = from + i / 14 * 8, k = i % 14;
            if (k == 0) head = d[frame];
            int pack = d[frame + 1 + k / 2];
            int z = k % 2 == 0 ? pack >> 4 : pack & 15;
            if (z > 7) z -= 16;
            int pair = head >> 4;
            int v = Clip(((z * (1 << (head & 15)) << 11) + 1024 + factors[2 * pair] * h1 + factors[2 * pair + 1] * h2) >> 11);
            y[at + i] = (short)v;
            h2 = h1;
            h1 = v;
        }
    }

    // ---------- files
    static int EncodeFile(string[] args)
    {
        byte[] t = File.ReadAllBytes(args[1]);
        int rate, start = int.Parse(args[4]);
        short[][] x = LoadWav(args[2], out rate);
        const int channels = 2;
        if (x.Length != channels) throw new Exception("the WAV file must be stereo");
        if (start >= 0 && start % BlockSamples != 0) throw new Exception("the loop must start at a multiple of 14336");
        if (U16(t, 6) != 0x40) throw new Exception("unknown header");

        int count = x[0].Length, blocks = (count + BlockSamples - 1) / BlockSamples;
        int lastSamples = count - (blocks - 1) * BlockSamples;
        int lastBytes = lastSamples / 14 * 8 + (lastSamples % 14 == 0 ? 0 : (lastSamples % 14 + 1) / 2 + 1), lastPadded = (lastBytes + 31) / 32 * 32;
        int full = (count + 13) / 14 * 8;
        var data = new byte[channels][];
        var factors = new short[channels][];
        var history = new short[channels][,]; // the two samples before every block, so that the game can start there
        var quality = new double[channels];
        Parallel.For(0, channels, c =>
        {
            factors[c] = Coefficients(x[c]);
            data[c] = new byte[full];
            history[c] = new short[blocks, 2];
            int h1 = 0, h2 = 0;
            for (int p = 0, f = 0; p < count; p += 14, f++)
            {
                if (p % BlockSamples == 0)
                {
                    history[c][p / BlockSamples, 0] = (short)h1;
                    history[c][p / BlockSamples, 1] = (short)h2;
                }
                EncodeFrame(x[c], p, Math.Min(14, count - p), factors[c], ref h1, ref h2, data[c], f * 8);
            }
            var y = new short[count];
            h1 = h2 = 0;
            Decode(data[c], 0, count, factors[c], ref h1, ref h2, y, 0);
            double signal = 0, noise = 0;
            for (int i = 0; i < count; i++)
            {
                double q = x[c][i] - y[i];
                signal += (double)x[c][i] * x[c][i];
                noise += q * q;
            }
            quality[c] = 10 * Math.Log10((signal + 1) / (noise + 1));
        });

        // INFO (taken from the template), SEEK (history of every block), DATA
        const int info = 0x40;
        if (I32(t, 0x18) != info) throw new Exception("unknown header");
        int seek = info + I32(t, info + 4), seekSize = (8 + 4 * channels * blocks + 31) / 32 * 32;
        int sound = seek + seekSize, first = sound + 0x20, size = first + (blocks - 1) * BlockBytes * channels + lastPadded * channels;
        var o = new byte[size];
        Array.Copy(t, o, seek);
        Put32(o, 0x0c, size);
        Put32(o, 0x24, seek);
        Put32(o, 0x28, seekSize);
        Put32(o, 0x30, sound);
        Put32(o, 0x34, size - sound);
        int stream = info + 8 + I32(t, info + 12);
        if (o[stream] != 2 || o[stream + 2] != channels) throw new Exception("the template has another format");
        o[stream + 1] = (byte)(start >= 0 ? 1 : 0);
        int[] numbers = { rate, Math.Max(start, 0), count, blocks, BlockBytes, BlockSamples, lastBytes, lastSamples, lastPadded };
        for (int i = 0; i < numbers.Length; i++) Put32(o, stream + 4 + 4 * i, numbers[i]);
        int table = info + 8 + I32(t, info + 8 + 16 + 4);
        if (I32(t, table) != channels) throw new Exception("the template has another format");
        for (int c = 0; c < channels; c++)
        {
            int entry = table + I32(t, table + 4 + 8 * c + 4), adpcm = entry + I32(t, entry + 4), loopBlock = Math.Max(start, 0) / BlockSamples;
            for (int i = 0; i < 16; i++) Put16(o, adpcm + 2 * i, factors[c][i]);
            Put16(o, adpcm + 32, data[c][0]);
            Put16(o, adpcm + 34, 0);
            Put16(o, adpcm + 36, 0);
            Put16(o, adpcm + 38, data[c][Math.Max(start, 0) / 14 * 8]);
            Put16(o, adpcm + 40, history[c][loopBlock, 0]);
            Put16(o, adpcm + 42, history[c][loopBlock, 1]);
        }
        PutText(o, seek, "SEEK");
        Put32(o, seek + 4, seekSize);
        for (int b = 0; b < blocks; b++)
            for (int c = 0; c < channels; c++)
            {
                Put16(o, seek + 8 + 4 * (b * channels + c), history[c][b, 0]);
                Put16(o, seek + 10 + 4 * (b * channels + c), history[c][b, 1]);
            }
        PutText(o, sound, "DATA");
        Put32(o, sound + 4, size - sound);
        for (int b = 0; b < blocks; b++)
        {
            bool last = b == blocks - 1;
            for (int c = 0; c < channels; c++)
                Array.Copy(data[c], b * BlockBytes, o, first + b * BlockBytes * channels + c * (last ? lastPadded : BlockBytes),
                    last ? Math.Min(lastBytes, full - b * BlockBytes) : BlockBytes);
        }
        File.WriteAllBytes(args[3], o);
        Console.WriteLine("{0}: {1:F1} s, loop {2}, {3:F1} MB, signal/noise {4:F1} {5:F1} dB", Path.GetFileName(args[3]), count / (double)rate,
            start < 0 ? "none" : (start / (double)rate).ToString("F2") + " s", size / 1048576.0, quality[0], quality[1]);
        return 0;
    }

    static int DecodeFile(string[] args)
    {
        byte[] t = File.ReadAllBytes(args[1]);
        int loops = args.Length > 3 ? int.Parse(args[3]) : 1;
        int info = I32(t, 0x18), stream = info + 8 + I32(t, info + 12), channels = t[stream + 2], rate = I32(t, stream + 4);
        int start = I32(t, stream + 8), count = I32(t, stream + 12), blocks = I32(t, stream + 16);
        int lastSamples = I32(t, stream + 32), lastPadded = I32(t, stream + 36);
        bool loop = t[stream + 1] != 0;
        int data = I32(t, 0x30) + 0x20, seek = I32(t, 0x24) + 8, table = info + 8 + I32(t, info + 8 + 16 + 4);
        int total = count + (loops - 1) * (count - start), wrong = 0;
        var y = new short[channels][];
        for (int c = 0; c < channels; c++)
        {
            int entry = table + I32(t, table + 4 + 8 * c + 4), adpcm = entry + I32(t, entry + 4);
            var factors = new short[16];
            for (int i = 0; i < 16; i++) factors[i] = S16(t, adpcm + 2 * i);
            y[c] = new short[total];
            int h1 = S16(t, adpcm + 34), h2 = S16(t, adpcm + 36);
            for (int b = 0; b < blocks; b++)
            {
                bool last = b == blocks - 1;
                int at = data + b * BlockBytes * channels + c * (last ? lastPadded : BlockBytes), history = seek + 4 * (b * channels + c);
                if (S16(t, history) != h1 || S16(t, history + 2) != h2) wrong++;
                if (loop && b * BlockSamples == start && (S16(t, adpcm + 40) != h1 || S16(t, adpcm + 42) != h2 || U16(t, adpcm + 38) != t[at])) wrong += 1000;
                Decode(t, at, last ? lastSamples : BlockSamples, factors, ref h1, ref h2, y[c], b * BlockSamples);
            }
            for (int r = 1; r < loops; r++) Array.Copy(y[c], start, y[c], count + (r - 1) * (count - start), count - start);
        }
        SaveWav(args[2], y, rate, total);
        Console.WriteLine("{0}: {1:F1} s, loop {2}, {3} Hz, wrong entries {4}", Path.GetFileName(args[1]), count / (double)rate,
            loop ? (start / (double)rate).ToString("F2") + " s" : "none", rate, wrong);
        return wrong;
    }
}
