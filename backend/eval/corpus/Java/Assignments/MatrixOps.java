public class MatrixOps {
    public static int[][] multiply(int[][] a, int[][] b) {
        int rows = a.length, cols = b[0].length, inner = b.length;
        int[][] out = new int[rows][cols];
        for (int i = 0; i < rows; i++)
            for (int j = 0; j < cols; j++)
                for (int k = 0; k < inner; k++)
                    out[i][j] += a[i][k] * b[k][j];
        return out;
    }

    public static int[][] transpose(int[][] a) {
        int[][] t = new int[a[0].length][a.length];
        for (int i = 0; i < a.length; i++)
            for (int j = 0; j < a[0].length; j++) t[j][i] = a[i][j];
        return t;
    }
}
